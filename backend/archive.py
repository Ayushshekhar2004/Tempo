"""Chess.com public archive client and SQLite persistence."""
import re
import json
from .limits import chunks, MiB, SizeLimit
from datetime import UTC, datetime
from threading import Lock

import httpx
from fastapi import HTTPException, Query
from sqlalchemy import JSON, case, func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class Game(Base):
    __tablename__ = "games"
    owner: Mapped[str] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(primary_key=True)
    ended: Mapped[int] = mapped_column(index=True)
    result: Mapped[str]
    payload: Mapped[dict] = mapped_column(JSON)


class Archive(Base):
    __tablename__ = "archives"
    owner: Mapped[str] = mapped_column(primary_key=True)
    month: Mapped[str] = mapped_column(primary_key=True)
    checked: Mapped[int]


def fetch(client, path, key):
    try:
        limit = MiB if key == "archives" else 64 * MiB
        with client.stream("GET", path, headers={"Accept-Encoding": "identity"}) as response:
            if response.status_code == 404:
                raise HTTPException(404, "Archive not found. Check your Chess.com username.")
            if response.status_code == 429:
                raise HTTPException(429, "Chess.com has limited requests. Try again later.")
            response.raise_for_status()
            content = bytearray()
            for block in chunks(response, limit):
                content.extend(block)
        items = json.loads(content)[key]
        if not isinstance(items, list):
            raise ValueError()
        return items
    except SizeLimit as exc:
        raise HTTPException(502, "Archive too large or unexpectedly compressed.") from exc
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(502, "Could not read Chess.com. Check your connection and retry.") from exc


def record(owner, game):
    white, black = game["white"], game["black"]
    if white["username"].lower() == owner:
        player, opponent = white, black
    elif black["username"].lower() == owner:
        player, opponent = black, white
    else:
        raise ValueError()
    outcome = ("Win" if player["result"] == "win" else
               "Loss" if opponent["result"] == "win" else "Draw")
    if not game["pgn"] or not game["url"].startswith("https://www.chess.com/"):
        raise ValueError()
    return dict(owner=owner, url=game["url"], ended=int(game["end_time"]),
                result=outcome, payload=game)


def sync(engine, owner):
    with Session(engine) as session:
        previous = dict(session.execute(select(Archive.month, Archive.checked)
                        .where(Archive.owner == owner)).all())
    added = 0
    with httpx.Client(base_url=f"https://api.chess.com/pub/player/{owner}/games/",
                      headers={"User-Agent": "TempoChess/0.2 (local game archive)"},
                      timeout=30) as client:
        archives = fetch(client, "archives", "archives")
        months = set()
        for link in archives:
            match = re.search(r"/games/(\d{4}/(?:0[1-9]|1[0-2]))$", str(link))
            if not match:
                raise HTTPException(502, "Unexpected Chess.com archive format.")
            months.add(match[1])
        for month in sorted(months, reverse=True):
            # Revisit months last checked before they closed, including the newest.
            checked = datetime.fromtimestamp(previous.get(month, 0), UTC)
            if month != max(months) and checked.strftime("%Y/%m") > month:
                continue
            stamp = int(datetime.now(UTC).timestamp())
            games = fetch(client, month, "games")
            try:
                rows = [record(owner, g) for g in games]
            except (KeyError, ValueError, TypeError, AttributeError) as exc:
                raise HTTPException(502, f"Unexpected game data in {month}. Retry sync.") from exc
            with engine.begin() as conn:
                if rows:
                    added += conn.execute(insert(Game).on_conflict_do_nothing(), rows).rowcount
                stmt = insert(Archive).values(owner=owner, month=month, checked=stamp)
                conn.execute(stmt.on_conflict_do_update(
                    index_elements=["owner", "month"], set_={"checked": stamp}))
    return {"added": added}


def register(app, engine, profile):
    lock = Lock()

    def owner():
        settings = profile()
        if not settings:
            raise HTTPException(409, "Save a Chess.com username first.")
        return settings.username.lower()

    @app.post("/api/sync")
    def import_games():
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "A sync is already running.")
        try:
            return sync(engine, owner())
        finally:
            lock.release()

    @app.get("/api/games")
    def history(page: int = Query(1, ge=1), opponent: str = Query("", max_length=80),
                result: str = "", mode: str = "", reviewed: bool | None = None):
        from .analysis import Review, VERSION
        user = owner()
        with Session(engine) as session:
            counts = dict(session.execute(select(Game.result, func.count())
                          .where(Game.owner == user).group_by(Game.result)).all())
            query = select(Game, Review.report["accuracy"]).outerjoin(
                Review, (Review.owner == Game.owner) & (Review.url == Game.url) &
                (Review.report["version"].as_integer() == VERSION)).where(Game.owner == user)
            if opponent.strip():
                white = Game.payload["white"]["username"].as_string()
                black = Game.payload["black"]["username"].as_string()
                rival = case((func.lower(white) == user, black), else_=white)
                query = query.where(func.lower(rival).contains(opponent.strip().lower(), autoescape=True))
            if mode:
                query = query.where(Game.payload["time_class"].as_string() == mode)
            if result:
                query = query.where(Game.result == result)
            if reviewed is not None:
                query = query.where(Review.url.is_not(None) if reviewed else Review.url.is_(None))
            matched = session.scalar(query.with_only_columns(func.count(), maintain_column_froms=True))
            games = session.execute(query.order_by(Game.ended.desc(), Game.url)
                                    .limit(20).offset((page - 1) * 20))
            rows = []
            for game, accuracy in games:
                data = game.payload
                side = "white" if data["white"]["username"].lower() == user else "black"
                opponent = data["black" if side == "white" else "white"]
                rows.append(dict(url=game.url, ended=game.ended, result=game.result,
                                 reviewed=accuracy is not None, accuracy=(accuracy or {}).get(side),
                                 side=side, opponent=opponent["username"],
                                 rating=opponent.get("rating"), playerRating=data[side].get("rating"),
                                 mode=data.get("time_class"), rules=data.get("rules"),
                                 control=data.get("time_control")))
            last = session.scalar(select(func.max(Archive.checked)).where(Archive.owner == user))
            return dict(games=rows, counts=counts, total=sum(counts.values()), matched=matched, last=last)

    @app.get("/api/replay")
    def replay(url: str):
        with Session(engine) as session:
            game = session.get(Game, (owner(), url))
            if game is None:
                raise HTTPException(404, "Game not found in the active profile.")
            return {"pgn": game.payload["pgn"], "fen": game.payload.get("fen")}
