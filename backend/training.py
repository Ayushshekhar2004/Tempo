"""Personal training from verified, single-decision Stockfish positions."""
import io
import logging
from collections import Counter
from datetime import date, timedelta

import chess.engine
import chess.pgn
from fastapi import BackgroundTasks, HTTPException
from pydantic import BaseModel
from sqlalchemy import JSON, UniqueConstraint, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from .archive import Base, Game
from .insights import patterns, phase, TIPS


class CheckedGame(Base):
    __tablename__ = "puzzle_sources"
    owner: Mapped[str] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(primary_key=True)
    version: Mapped[int]


class Puzzle(Base):
    __tablename__ = "puzzles"
    __table_args__ = (UniqueConstraint("owner", "position"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(index=True)
    position: Mapped[str]
    theme: Mapped[str]
    detail: Mapped[dict] = mapped_column(JSON)
    due: Mapped[date | None]
    streak: Mapped[int] = mapped_column(default=0)


class Attempt(Base):
    __tablename__ = "puzzle_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    puzzle: Mapped[int] = mapped_column(index=True)
    day: Mapped[date]
    played: Mapped[str]
    result: Mapped[str]


def verify(engine, board, best):
    from .analysis import advantage

    lines = engine.analyse(board, chess.engine.Limit(depth=16, time=1.5), multipv=2)
    if len(lines) != 2 or not all(line.get("pv") for line in lines):
        return None
    top, other = lines
    if top["pv"][0].uci() != best:
        return None
    scores = [advantage(line["score"].pov(board.turn)) for line in lines]
    if scores[0] < 40 or scores[0] - scores[1] < 10:
        return None
    return board.variation_san(top["pv"][:5])


def extract(engine, game, report):
    data = game.payload
    white = data["white"]["username"].lower() == game.owner
    parsed = chess.pgn.read_game(io.StringIO(data["pgn"]))
    board = parsed.board()
    seconds = None
    for i, node in enumerate(parsed.mainline()):
        mark = report["grades"][i]
        if board.turn == white and mark["label"] in ("Blunder", "Mistake"):
            before, after = report["positions"][i:i+2]
            best = before["arrow"]
            if best and best != node.move.uci() and (before["white"] if white else 100-before["white"]) >= 40:
                line = verify(engine, board, best)
                if line:
                    tags = list(patterns(board, node.move, before, after, seconds))
                    theme = tags[0] if tags else phase(board) + " errors"
                    source = dict(url=game.url, result=game.result, mode=data.get("time_class","chess"),
                                  ended=game.ended, rules="chess", side="white" if white else "black", ply=i+1)
                    detail = dict(game=source, fen=board.fen(), answer=best, san=before["best"],
                                  original=board.san(node.move), line=line, severity=mark["label"],
                                  loss=mark["loss"], opponent=data["black" if white else "white"]["username"])
                    yield dict(owner=game.owner, position=" ".join(board.fen().split()[:4]),
                               theme=theme, detail=detail)
        if board.turn == white:
            seconds = node.clock()
        board.push(node.move)


def pending(db, owner):
    from .analysis import Review, VERSION
    with Session(db) as session:
        checked = select(CheckedGame.url).where(CheckedGame.owner == owner, CheckedGame.version == VERSION)
        return list(session.scalars(select(Game.url).join(Review, (Game.url == Review.url) &
            (Game.owner == Review.owner)).where(Game.owner == owner, Game.url.not_in(checked),
            Review.report["version"].as_integer() == VERSION).order_by(Game.ended.desc())))


def generate(db, owner, urls, path, update, stopping):
    from .analysis import Review, VERSION
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        engine.configure({"Threads": 1, "Hash": 64})
        for url in urls:
            if stopping():
                break
            key = owner, url
            with Session(db) as session:
                game = session.get(Game, key)
                report = session.get(Review, key).report
                session.expunge(game)
            puzzles = list(extract(engine, game, report))
            with Session(db) as session, session.begin():
                for row in puzzles:
                    session.execute(insert(Puzzle).values(**row).on_conflict_do_nothing())
                session.merge(CheckedGame(owner=owner, url=url, version=VERSION))
            update()


def schedule(puzzles, attempts, today):
    """Allocate existing due dates and fresh positions. Future retries are unknown."""
    today_ids = {a.puzzle for a in attempts if a.day == today}
    priorities = Counter(p.theme for p in puzzles)
    by_id = {p.id: p for p in puzzles}
    for attempt in attempts:
        if attempt.result != "Solved":
            priorities[by_id[attempt.puzzle].theme] += 2
    available = sorted(puzzles, key=lambda p: (p.due or date.max, -priorities[p.theme],
                                                -p.detail["loss"], p.id))
    days = []
    for offset in range(7):
        day = today + timedelta(days=offset)
        done = [by_id[i] for i in today_ids] if not offset else []
        eligible = [p for p in available if not p.due or p.due <= day]
        # Mix themes after two exercises of a kind, without delaying due reviews.
        seen = Counter(p.theme for p in done)
        def rank(p):
            seen[p.theme] += 1
            return 0 if p.due else (seen[p.theme]-1)//2
        eligible.sort(key=rank)
        chosen = eligible[:max(0, 5-len(done))]
        if not offset:
            queue = eligible
        ids = {p.id for p in chosen}
        available = [p for p in available if p.id not in ids]
        themes = Counter(p.theme for p in done+chosen)
        focus = themes.most_common(1)[0][0] if themes else None
        days.append(dict(day=day, count=len(done+chosen), focus=focus,
                         tip=TIPS[focus] if focus else "Rest or review a game in Insights."))
    return dict(days=days, total=len(puzzles), completed=len(today_ids),
                solved=sum(a.result == "Solved" for a in attempts if a.day == today),
                attempts=len(attempts), remaining=len(queue),
                correct=sum(a.result == "Solved" for a in attempts),
                next_due=min((p.due for p in puzzles if p.due and p.due > today), default=None),
                puzzle=public(queue[0]) if queue else None)


def public(p):
    info = p.detail
    return dict(id=p.id, fen=info["fen"], opponent=info["opponent"],
                hint=info["answer"][:2] if info.get("hinted") else "",
                move=(info["game"]["ply"]+1)//2, review=p.due is not None)


class Answer(BaseModel):
    move: str


def register_training(app, db, user, lock, running, batch):
    from .analysis import executable
    job = {}

    def build(owner, urls, path):
        def advance():
            with lock:
                job["done"] += 1

        def stopping():
            return job["stop"] or getattr(app.state, "shutting_down", lambda: False)()

        try:
            generate(db, owner, urls, path, advance, stopping)
        except Exception:
            logging.exception("Puzzle verification failed")
            with lock:
                job["failed"] = True
        finally:
            with lock:
                job["active"] = False

    @app.get("/api/training")
    def plan():
        owner = user()
        with Session(db) as s:
            puzzles = list(s.scalars(select(Puzzle).where(Puzzle.owner == owner)))
            attempts = list(s.scalars(select(Attempt).join(Puzzle, Attempt.puzzle == Puzzle.id)
                                      .where(Puzzle.owner == owner)))
            result = schedule(puzzles, attempts, date.today())
        with lock:
            result["job"] = dict(job) if job.get("owner") == owner else {}
            result["busy"] = bool(running or batch.get("active") or job.get("active"))
        result["pending"] = len(pending(db, owner))
        return result

    @app.post("/api/training/generate")
    def start(tasks: BackgroundTasks):
        owner = user()
        with lock:
            if running or batch.get("active") or job.get("active"):
                raise HTTPException(409, "Stockfish is busy. Retry after the current job.")
            urls = pending(db, owner)
            if not urls:
                return {"total": 0}
            path = executable()
            if not path:
                raise HTTPException(503, "Stockfish is unavailable.")
            job.clear()
            job.update(owner=owner, active=True, done=0, total=len(urls), stop=False)
            tasks.add_task(build, owner, urls, path)
            return dict(job)

    @app.post("/api/training/stop")
    def stop():
        with lock:
            if job.get("owner") == user():
                job["stop"] = True
        return {"ok": True}

    def lookup(session, owner, puzzle_id):
        puzzle = session.get(Puzzle, puzzle_id)
        if not puzzle or puzzle.owner != owner:
            raise HTTPException(404, "Puzzle unavailable.")
        return puzzle

    @app.post("/api/training/{puzzle_id}/hint")
    def hint(puzzle_id: int):
        with lock, Session(db) as s, s.begin():
            puzzle = lookup(s, user(), puzzle_id)
            if puzzle.due and puzzle.due > date.today():
                raise HTTPException(409, "Already practiced. Refresh your plan.")
            puzzle.detail = {**puzzle.detail, "hinted": True}
            return {"square": puzzle.detail["answer"][:2]}

    @app.post("/api/training/{puzzle_id}/answer")
    def submit(puzzle_id: int, body: Answer):
        owner = user()
        today = date.today()
        with lock, Session(db) as s, s.begin():
            puzzle = lookup(s, owner, puzzle_id)
            if puzzle.due and puzzle.due > today:
                raise HTTPException(409, "Already practiced. Refresh your plan.")
            info = puzzle.detail
            board = chess.Board(info["fen"])
            played = None
            if body.move != "reveal":
                try:
                    move = board.parse_uci(body.move)
                    if not move:
                        raise ValueError()
                    played = board.san(move)
                except ValueError:
                    raise HTTPException(422, "Choose a legal move.")
            matched = played is not None and move.uci() == info["answer"]
            result = ("Revealed" if not played else "Missed" if not matched else
                      "Assisted" if info.get("hinted") else "Solved")
            puzzle.detail = {**info, "hinted": False}
            puzzle.streak = puzzle.streak + 1 if result == "Solved" else 0
            interval = (1, 2, 4, 7, 14, 30)[min(5, puzzle.streak)]
            puzzle.due = today + timedelta(days=interval)
            s.add(Attempt(puzzle=puzzle.id, day=today, played=body.move, result=result))
            return dict(**info, theme=puzzle.theme, tip=TIPS[puzzle.theme],
                        played=played, result=result, due=puzzle.due)

    return job
