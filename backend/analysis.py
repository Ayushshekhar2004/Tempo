"""Local, single-worker review of completed games."""
import io
import logging
import math
import os
from .paths import HOME
from threading import Lock

import chess
import chess.engine
import chess.pgn
from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import JSON, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .archive import Base, Game
from .classification import decorate

DEPTH = 14
VERSION = 1


class InsightsRange(Base):
    __tablename__ = "insights_range"
    owner: Mapped[str] = mapped_column(primary_key=True)
    limit: Mapped[int]


class Review(Base):
    __tablename__ = "reviews"
    owner: Mapped[str] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(primary_key=True)
    report: Mapped[dict] = mapped_column(JSON)


def executable():
    name = "stockfish.exe" if os.name == "nt" else "stockfish"
    local = HOME / "engines" / name
    if local.is_file() and not local.is_symlink():
        return str(local)
    custom = os.getenv("STOCKFISH_PATH")
    if custom and os.path.isabs(custom) and os.path.isfile(custom):
        return custom
    return None


def advantage(score):
    if score.is_mate():
        return 100 if score > chess.engine.Cp(0) else 0
    return 100 / (1 + math.exp(-max(-5000, min(5000, score.score())) / 250))


def position(engine, board):
    outcome = board.outcome()
    if outcome:
        score = (chess.engine.Cp(0) if outcome.winner is None else
                 chess.engine.MateGiven if outcome.winner else chess.engine.Mate(0))
        pv = []
    else:
        info = engine.analyse(board, chess.engine.Limit(depth=DEPTH, time=1.0))
        score = info["score"].white()
        pv = info.get("pv", [])
    return dict(cp=score.score(), mate=score.mate(), white=advantage(score),
                best=board.san(pv[0]) if pv else None,
                arrow=pv[0].uci() if pv else None,
                line=board.variation_san(pv[:5]))


def grade(before, after, move, white):
    best = before["arrow"] == move.uci()
    delta = (before["white"] - after["white"]) * (1 if white else -1)
    loss = 0 if best else max(0, delta)
    label = ("Best" if best else "Blunder" if loss >= 20 else
             "Mistake" if loss >= 10 else "Inaccuracy" if loss >= 5 else "Good")
    return dict(label=label, loss=round(loss, 2), accuracy=100 * math.exp(-loss / 25))


def analyse(path, pgn, progress):
    game = chess.pgn.read_game(io.StringIO(pgn))
    if not game or game.errors:
        raise ValueError("Invalid PGN")
    board = game.board()
    moves = list(game.mainline_moves())
    positions, grades = [], []
    totals = {"white": [], "black": []}
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        engine.configure({"Threads": 1, "Hash": 64})
        positions.append(position(engine, board))
        for i, move in enumerate(moves):
            white = board.turn
            board.push(move)
            positions.append(position(engine, board))
            mark = grade(positions[-2], positions[-1], move, white)
            grades.append(mark)
            totals["white" if white else "black"].append(mark["accuracy"])
            progress(i + 1, len(moves))
        name = engine.id["name"]
    accuracy = {k: round(sum(v) / len(v), 1) if v else None for k, v in totals.items()}
    return dict(version=VERSION, engine=name, depth=DEPTH, positions=positions,
                grades=grades, accuracy=accuracy)


def register_reviews(app, db, profile):
    lock = Lock()
    running = {}
    failures = set()
    batch = {}

    def target(url):
        settings = profile()
        key = (settings.username.lower(), url) if settings else None
        with Session(db) as session:
            game = session.get(Game, key) if key else None
            if not game:
                raise HTTPException(404, "Game unavailable in this profile.")
            if game.payload.get("rules") != "chess":
                raise HTTPException(422, "Only standard chess is supported.")
            return key, game.payload["pgn"]

    def worker(key, path, pgn):
        def update(done, total):
            with lock:
                running[key] = dict(status="running", done=done, total=total)

        try:
            report = analyse(path, pgn, update)
            with Session(db) as session, session.begin():
                session.merge(Review(owner=key[0], url=key[1], report=report))
        except Exception:
            logging.exception("Local review failed")
            with lock:
                failures.add(key)
        finally:
            with lock:
                running.pop(key, None)

    def status(key, pgn):
        if key in running:
            return running[key]
        with Session(db) as session:
            review = session.get(Review, key)
            if review and review.report["version"] == VERSION:
                return dict(status="ready", report=decorate(pgn, review.report))
        return dict(status="failed" if key in failures else "idle")

    @app.get("/api/review")
    def get_review(url: str):
        key, pgn = target(url)
        with lock:
            return status(key, pgn)

    @app.post("/api/review")
    def start_review(url: str, tasks: BackgroundTasks):
        key, pgn = target(url)
        with lock:
            current = status(key, pgn)
            if current["status"] in ("ready", "running"):
                return current
            if running or batch.get("active") or training.get("active"):
                raise HTTPException(409, "Another game is being reviewed. Try again shortly.")
            path = executable()
            if not path:
                raise HTTPException(503, "Install Stockfish in engines/ or set STOCKFISH_PATH.")
            failures.discard(key)
            running[key] = dict(status="running", done=0)
            tasks.add_task(worker, key, path, pgn)
            return running[key]

    @app.post("/api/review/compare")
    def compare(url: str, ply: int, attempt: str | None = None):
        from .comparison import deeper_comparison

        key, pgn = target(url)
        with Session(db) as session:
            review = session.get(Review, key)
            if not review or review.report["version"] != VERSION:
                raise HTTPException(409, "Review this game first.")
            if not 1 <= ply <= len(review.report["grades"]):
                raise HTTPException(422, "Select a reviewed move.")
        game = chess.pgn.read_game(io.StringIO(pgn))
        board = game.board()
        standard = board.fen() == chess.STARTING_FEN
        for i, move in enumerate(game.mainline_moves(), 1):
            if i == ply:
                break
            board.push(move)
        else:
            raise HTTPException(422, "Move unavailable.")
        if attempt is not None:
            try:
                candidate = chess.Move.from_uci(attempt)
            except ValueError:
                raise HTTPException(422, "Choose a legal retry move.")
            if not board.is_legal(candidate):
                raise HTTPException(422, "Choose a legal retry move.")
            move = candidate
        path = executable()
        if not path:
            raise HTTPException(503, "Install Stockfish to search for more moves.")
        with lock:
            if running or batch.get("active") or training.get("active"):
                raise HTTPException(409, "Stockfish is busy. Try again after the current analysis.")
            running["comparison"] = dict(status="running", done=0)
        try:
            return deeper_comparison(path, board, move, standard)
        except (chess.engine.EngineError, OSError, ValueError, TimeoutError):
            raise HTTPException(503, "Stockfish could not finish the comparison. The saved review is unchanged.")
        finally:
            with lock:
                running.pop("comparison", None)

    def user():
        settings = profile()
        if not settings:
            raise HTTPException(409, "Save a profile first.")
        return settings.username.lower()

    def validate_limit(limit):
        if limit not in (10, 25, 50, 0):
            raise HTTPException(422, "Choose 10, 25, 50 or all games.")

    @app.get("/api/insights/range")
    def read_range():
        with Session(db) as session:
            saved = session.get(InsightsRange, user())
            return saved.limit if saved else 10

    @app.post("/api/insights/range")
    def save_range(limit: int):
        validate_limit(limit)
        owner = user()
        with Session(db) as session, session.begin():
            session.merge(InsightsRange(owner=owner, limit=limit))
        return limit

    def window(owner, limit):
        validate_limit(limit)
        query = select(Game.url).where(Game.owner == owner,
                    Game.payload["rules"].as_string() == "chess").order_by(Game.ended.desc(), Game.url)
        with Session(db) as session:
            return list(session.scalars(query.limit(limit or None)))

    def run_batch(owner, urls, path):
        try:
            for url in urls:
                key = (owner, url)
                with lock:
                    if batch["stopping"] or getattr(app.state, "shutting_down", lambda: False)():
                        break
                    failures.discard(key)
                    running[key] = dict(status="running", done=0)
                with Session(db) as session:
                    pgn = session.get(Game, key).payload["pgn"]
                worker(key, path, pgn)
                with lock:
                    batch["failed" if key in failures else "done"] += 1
        except Exception:
            logging.exception("Batch interrupted")
            with lock:
                batch["interrupted"] = True
        finally:
            with lock:
                running.pop(key, None)
                batch["active"] = False

    def snapshot(owner):
        if batch.get("owner") != owner:
            return dict(active=False, busy=bool(running or batch.get("active")))
        return dict(**batch, current=next(iter(running.values()), None) if batch["active"] else None,
                    busy=bool(running or batch["active"]))

    @app.get("/api/batch")
    def progress():
        with lock:
            return snapshot(user())

    @app.post("/api/batch/stop")
    def stop():
        with lock:
            owner = user()
            if batch.get("owner") == owner and batch["active"]:
                batch["stopping"] = True
            return snapshot(owner)

    @app.post("/api/batch")
    def start_batch(tasks: BackgroundTasks, limit: int = 10):
        owner = user()
        urls = window(owner, limit)
        with lock:
            if running or batch.get("active") or training.get("active"):
                raise HTTPException(409, "Stockfish is busy. Try again after this review.")
            with Session(db) as session:
                cached = set(session.scalars(select(Review.url).where(
                    Review.owner == owner, Review.report["version"].as_integer() == VERSION)))
            pending = [url for url in urls if url not in cached]
            path = executable()
            if pending and not path:
                raise HTTPException(503, "Stockfish is unavailable.")
            batch.clear()
            batch.update(owner=owner, active=bool(pending), total=len(pending), done=0,
                         failed=0, stopping=False, limit=limit)
            if pending:
                tasks.add_task(run_batch, owner, pending, path)
            return snapshot(owner)

    @app.get("/api/insights")
    def insights(limit: int = 10):
        from .insights import summarize

        owner = user()
        urls = window(owner, limit)
        with Session(db) as session:
            rows = session.execute(select(Game, Review.report).join(
                Review, (Game.url == Review.url) & (Game.owner == Review.owner)
            ).where(Game.owner == owner, Game.url.in_(urls),
                    Review.report["version"].as_integer() == VERSION)).all()
        return dict(total=len(urls), **summarize(owner, rows))

    from .coach import register_coach
    register_coach(app, db, user, insights, Review, VERSION)

    from .training import register_training
    training = register_training(app, db, user, lock, running, batch)
