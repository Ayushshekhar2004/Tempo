"""Local-only Qwen coaching over verified, profile-scoped engine data."""
import hashlib
import io
import json
import os
import socket
import subprocess
import time
from threading import Lock

import chess.pgn
import httpx
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, Mapped, mapped_column
from sqlalchemy.dialects.sqlite import insert

from . import evidence
from .archive import Base, Game
from .classification import decorate
from .comparison import coach_evidence
from .insights import patterns, phase

from .paths import HOME
MODEL = "qwen3:4b-instruct"
SYSTEM = """You are Tempo, a practical chess coach. Speak directly to the player in plain English.
Answer the chess question directly in under 110 words. Use plain text, without asterisks. Use only the supplied review as evidence.
Never invent a move, tactic, causal explanation or statistic. If evidence is missing, say so.
Only quote moves from the provided engine lines or played move. A suggested line is hypothetical.
Distinguish the player's moves from their opponent's. Positive centipawns favor White.
For a move question, use key_evidence first. Name a specific piece, square or reply and why it
matters. Compare the game move with the alternative when supported. Label any hypothetical reply.
If the evidence cannot explain a score difference, say so. Do not invent the engine’s reasoning.
Comparison variations are hypothetical after the first played move. Material change counts only
the displayed plies, may precede a recapture and is not an evaluation or guaranteed gain.
A move can attack a piece without winning it. Never assume the opponent played the top reply.
For practice priorities use the supplied priority, its rate and one recurring tactic.
Treat recurring patterns as clues. Give one useful practice action. No Markdown headings or tables."""


class Explanation(Base):
    __tablename__ = "explanations"
    owner: Mapped[str] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(primary_key=True)
    ply: Mapped[int] = mapped_column(primary_key=True)
    fingerprint: Mapped[str]
    answer: Mapped[str]


class Exchange(BaseModel):
    question: str = Field(max_length=400)
    answer: str = Field(max_length=1600)


class Request(BaseModel):
    automatic: bool = False
    question: str = Field(min_length=1, max_length=400, pattern=r"\S")
    history: list[Exchange] = Field(default_factory=list, max_length=2)
    limit: int = 10
    url: str | None = None
    ply: int = Field(default=0, ge=0)


class Ollama:
    def __init__(self):
        self.process = None
        self.lock = Lock()
        self.configure()

    def configure(self):
        import sys
        from .ai_setup import executable
        self.binary = HOME / "engines" / "ollama" / executable(sys.platform)
        self.local = self.binary.is_file() and not self.binary.is_symlink()
        self.external = os.getenv("TEMPO_EXTERNAL_OLLAMA") == "1" and not self.local
        self.host = "127.0.0.1:11434"
        self.cpu = False
        if self.local:
            with socket.socket() as port:
                port.bind(("127.0.0.1", 0))
                self.host = f"127.0.0.1:{port.getsockname()[1]}"

    def close(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

    def start(self):
        if not self.local and not self.external:
            raise ValueError("Set up private Ollama in Tempo settings.")
        if self.local and (self.process is None or self.process.poll() is not None):
            home = HOME / "models" / "runtime"
            home.mkdir(parents=True, exist_ok=True)
            env = dict(os.environ, HOME=str(home), OLLAMA_HOST=self.host,
                       OLLAMA_MODELS=str(home.parent), OLLAMA_NO_CLOUD="1",
                       OLLAMA_NUM_PARALLEL="1", OLLAMA_CONTEXT_LENGTH="4096")
            if self.cpu:
                env.update(LLAMA_ARG_DEVICE="none", LLAMA_ARG_KV_OFFLOAD="false")
            if os.name == "nt":
                env["USERPROFILE"] = str(home)
            if "LD_LIBRARY_PATH_ORIG" in env:
                env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
            elif os.environ.get("_PYI_APPLICATION_HOME_DIR"):
                env.pop("LD_LIBRARY_PATH", None)
            self.process = subprocess.Popen([str(self.binary), "serve"], env=env,
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ready(self, client, model=MODEL):
        self.start()
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                response = client.get("/api/tags", timeout=3)
                response.raise_for_status()
                if not any(m["name"] == model for m in response.json()["models"]):
                    raise ValueError("Selected Qwen model is missing. Check Tempo settings.")
                return
            except (httpx.ConnectError, httpx.ReadTimeout):
                if not self.local:
                    break
                time.sleep(.2)
        raise ValueError("Ollama is unavailable. Check the local setup and retry.")

    def stream(self, messages, model=MODEL, *, format=None):
        if not self.lock.acquire(blocking=False):
            yield packet(busy=True, error="The coach is answering another question. Please retry.")
            return
        try:
            with httpx.Client(base_url="http://" + self.host, trust_env=False, timeout=180) as client:
                self.ready(client, model)
                body = dict(model=model, think=False, messages=messages, stream=True, keep_alive="2m",
                            options=dict(num_ctx=4096, num_predict=320, temperature=0.2))
                if format:
                    body["format"] = format
                    body["options"].update(num_predict=110, temperature=0)
                try:
                    yield from self.generate(client, body)
                except httpx.HTTPStatusError as exc:
                    if not self.local or self.cpu or exc.response.status_code != 500:
                        raise
                    # Some macOS environments expose a Metal device but no usable queue.
                    self.close()
                    self.cpu = True
                    self.ready(client, model)
                    yield from self.generate(client, body)
        except (httpx.HTTPError, OSError, KeyError, json.JSONDecodeError):
            yield packet(error="Local Qwen could not respond. Close memory-heavy apps and retry.")
        except ValueError as exc:
            yield packet(error=str(exc))
        finally:
            self.lock.release()

    def generate(self, client, body):
        if self.cpu:
            body["options"]["num_gpu"] = 0
        with client.stream("POST", "/api/chat", json=body) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                chunk = json.loads(line)
                if "error" in chunk:
                    break
                text = chunk["message"]["content"]
                if text:
                    yield packet(text=text)
                if chunk.get("done"):
                    yield packet(done=True)
                    return
        yield packet(error="The coach stopped early. Please retry.")


def packet(**fields):
    return json.dumps(fields) + "\n"


def overview(stats):
    if not stats["reviewed"]:
        raise HTTPException(409, "Analyze at least one game first.")
    summary = {k: stats[k] for k in ("reviewed", "accuracy", "blunders", "sides", "phases")}
    eligible = [p for p in stats["phases"] if p["moves"] >= 20]
    if eligible:
        worst = max(eligible, key=lambda p: p["errors"] / p["moves"])
        if worst["errors"]:
            summary["priority"] = dict(phase=worst["name"],
                reason="Highest mistake or blunder rate among phases with at least 20 decisions",
                error_percent=round(100 * worst["errors"] / worst["moves"], 1))
    summary["instruction"] = "Do not give move notation. Error rates combine mistakes and blunders."
    summary["patterns"] = [
        dict(pattern=f["title"], games=f["games"], occurrences=f["count"])
        for f in stats["findings"][:8]
    ]
    return summary


def move_facts(board, move):
    """Describe board changes using legal moves, independent of the model."""
    piece = board.piece_at(move.from_square)
    fact = dict(side=chess.COLOR_NAMES[board.turn], piece=chess.piece_name(piece.piece_type),
                move=board.san(move), origin=chess.square_name(move.from_square),
                destination=chess.square_name(move.to_square))
    if board.is_capture(move):
        fact["captures"] = "pawn" if board.is_en_passant(move) else chess.piece_name(
            board.piece_type_at(move.to_square))
    trial = board.copy(stack=False)
    trial.push(move)
    if trial.is_check():
        fact["check"] = True
    attacks = [chess.piece_name(trial.piece_type_at(sq)) + " on " + chess.square_name(sq)
               for sq in trial.attacks(move.to_square)
               if trial.color_at(sq) == trial.turn and trial.piece_type_at(sq) != chess.PAWN]
    if attacks:
        fact["attacks"] = attacks
    return fact


def decision(game, report, ply):
    if ply > len(report["grades"]):
        raise HTTPException(422, "Select a recorded move.")
    board = chess.pgn.read_game(io.StringIO(game.payload["pgn"]))
    side = "white" if game.payload["white"]["username"].lower() == game.owner else "black"
    node = board
    for _ in range(ply):
        node = node.variation(0)
    now = report["positions"][ply]
    data = dict(player=side, current_best_line=now["line"], white_cp=now["cp"], mate=now["mate"])
    board = node.board()
    if now.get("arrow"):
        data["suggested_next_move"] = move_facts(board, chess.Move.from_uci(now["arrow"]))
    if ply:
        before = report["positions"][ply-1]
        prev = node.parent.board()
        grade = report["grades"][ply-1]
        data["played_details"] = move_facts(prev, node.move)
        if before.get("arrow"):
            data["engine_choice_before"] = move_facts(prev, chess.Move.from_uci(before["arrow"]))
        data.update(mover="white" if prev.turn else "black", played=node.san(),
                    phase=phase(prev), move_number=prev.fullmove_number,
                    best_instead=before["line"], previous_white_cp=before["cp"],
                    previous_mate=before["mate"], classification=grade["label"], board_changes=grade["ideas"],
                    comparison=coach_evidence(grade["comparison"]),
                    strategy=grade["strategy"][:3], structure=grade["structure"][:3], tactics=grade["tactics"][:3])
        if grade["severity"] in ("Mistake", "Blunder"):
            data["possible_patterns"] = list(patterns(prev, node.move, before, now, None))
    return data


def register_coach(app, db, user, insights, review_model, version):
    ollama = Ollama()
    app.state.ollama = ollama

    def explain(key, ply, facts, model):
        items = evidence.evidence_for(facts)
        if not items:
            yield packet(fallback=True, text="No additional board evidence for this move.")
            yield packet(done=True)
            return
        messages, schema = evidence.prompt(facts, items)
        digest = hashlib.sha256(json.dumps([model, messages, schema]).encode()).hexdigest()
        with Session(db) as session:
            row = session.get(Explanation, (*key, ply))
            cached = (evidence.checked(row.answer, items, facts["played"])
                      if row and row.fingerprint == digest else None)
        if cached:
            yield packet(**cached, cached=True)
            yield packet(done=True)
            return

        # Keep partial output private until the entire structured response passes.
        raw = ""
        for line in ollama.stream(messages, model, format=schema):
            chunk = json.loads(line)
            if chunk.get("error"):
                yield line
                return
            raw += chunk.get("text", "")
            if len(raw) > 2048:
                break
            if not chunk.get("done"):
                continue
            result = evidence.checked(raw, items, facts["played"])
            if not result:
                break
            with db.begin() as conn:
                stmt = insert(Explanation).values(owner=key[0], url=key[1], ply=ply,
                                                  fingerprint=digest, answer=raw)
                conn.execute(stmt.on_conflict_do_update(
                    index_elements=["owner", "url", "ply"],
                    set_={"fingerprint": digest, "answer": raw}))
            yield packet(**result)
            yield packet(done=True)
            return
        yield packet(fallback=True, text=items[0]["text"], evidence=items[0])
        yield packet(done=True)

    @app.post("/api/coach")
    def coach(request: Request):
        prefs = app.state.preferences()
        model = prefs.model
        if model == "off" or (request.automatic and not prefs.auto):
            raise HTTPException(409, "Enable local coaching in settings first.")
        if request.automatic and (not request.url or not request.ply):
            raise HTTPException(422, "Select a move first.")
        if request.url is None:
            facts = overview(insights(request.limit))
        else:
            key = (user(), request.url)
            with Session(db) as session:
                game = session.get(Game, key)
                review = session.get(review_model, key)
                if not game or not review or review.report["version"] != version:
                    raise HTTPException(409, "Run Stockfish on this game first.")
                facts = decision(game, decorate(game.payload["pgn"], review.report, selected_ply=request.ply), request.ply)
        if request.automatic:
            return StreamingResponse(explain(key, request.ply, facts, model),
                                     media_type="application/x-ndjson",
                                     headers={"Cache-Control": "no-store"})
        if request.url and request.ply:
            facts["key_evidence"] = evidence.evidence_for(facts)
        messages = [{"role": "system", "content": SYSTEM + "\nReview data: " + json.dumps(facts)}]
        for exchange in request.history:
            messages.append({"role": "user", "content": exchange.question})
            messages.append({"role": "assistant", "content": exchange.answer[:800]})
        messages.append({"role": "user", "content": request.question})
        return StreamingResponse(ollama.stream(messages, model), media_type="application/x-ndjson",
                                 headers={"Cache-Control": "no-store"})
