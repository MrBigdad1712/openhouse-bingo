from __future__ import annotations

import asyncio
import hashlib
import io
import os
import random
import socket
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

import edge_tts
import qrcode
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from decks import (
    build_number_pool,
    check_win,
    delete_custom_deck,
    generate_board,
    load_all_decks,
    save_custom_deck,
)

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
AUDIO_CACHE_DIR = BASE_DIR / "audio_cache"
AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
STAFF_PIN = os.environ.get("STAFF_PIN", "1234").strip() or "1234"


def generate_round_code(length: int = 6) -> str:
    return "".join(random.choices(CODE_ALPHABET, k=length))


def get_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


class GameState:
    def __init__(self) -> None:
        self.round_id: int = 1
        self.round_code: str = generate_round_code()
        self.status: str = "lobby"  # lobby | playing | ended
        self.mode: str = "numbers"  # numbers | quiz
        self.number_pool: int = 40  # 24 | 40 | 60 (M-A-T-H 4 columns)
        self.deck_id: str = "math_quick"
        self.free_center: bool = False
        self.win_mode: str = "1line"  # 1line | 2lines | full
        self.max_winners: int = 3
        self.spin_ms: int = 2200
        self.voice_id: str = "female"  # female | male
        self.voice_enabled: bool = True
        self.history_limit: int = 0  # 0 = all, 3 = last 3 only
        self.hide_prompt_on_mobile: bool = False  # False = show current prompt bar; True = force watching big screen

        self.pool_items: list[dict[str, str]] = []
        self.remaining_items: list[dict[str, str]] = []
        self.called_items: list[dict[str, str]] = []
        self.called_ids: set[str] = set()
        self.current_item: dict[str, str] | None = None
        self.reveal_answer: bool = False
        self.is_spinning: bool = False
        self.spin_task: asyncio.Task | None = None

        self.players: dict[str, dict[str, Any]] = {}
        self.winners: list[dict[str, Any]] = []

        self.host_sockets: set[WebSocket] = set()
        self.staff_sockets: set[WebSocket] = set()
        self.primary_host_ws: WebSocket | None = None
        self.player_sockets: dict[str, set[WebSocket]] = {}

        self.port: int = int(os.environ.get("PORT") or os.environ.get("BINGO_PORT") or "8080")
        self.public_url: str = (
            os.environ.get("BINGO_PUBLIC_URL")
            or os.environ.get("RENDER_EXTERNAL_URL")
            or ""
        ).strip().rstrip("/")

        self.rebuild_pool()

    def rebuild_pool(self) -> None:
        if self.mode == "numbers":
            self.pool_items = build_number_pool(self.number_pool)
        else:
            decks = load_all_decks()
            deck = decks.get(self.deck_id) or decks["math_quick"]
            self.deck_id = deck["id"]
            self.pool_items = [dict(it) for it in deck["items"]]
        self.remaining_items = list(self.pool_items)
        random.shuffle(self.remaining_items)
        self.called_items = []
        self.called_ids = set()
        self.current_item = None
        self.reveal_answer = False
        self.is_spinning = False
        self.winners = []

    def new_round(self, reset_players: bool = True) -> None:
        if self.spin_task and not self.spin_task.done():
            self.spin_task.cancel()
        self.round_id += 1
        self.round_code = generate_round_code()
        self.status = "lobby"
        self.rebuild_pool()
        if reset_players:
            self.players.clear()
            return
        for pid, p in self.players.items():
            board, marked = generate_board(
                self.mode, self.number_pool, self.deck_id, self.free_center
            )
            p["board"] = board
            p["marked"] = marked
            p["joined_round"] = self.round_id
            p["is_winner"] = False
            p["win_rank"] = None
            p["can_bingo"] = False
            p["winning_lines"] = []
            p["one_away"] = False
            p["missing_to_win"] = 4

    def to_lobby(self) -> None:
        if self.spin_task and not self.spin_task.done():
            self.spin_task.cancel()
        self.round_id += 1
        self.status = "lobby"
        self.rebuild_pool()
        for p in self.players.values():
            board, marked = generate_board(
                self.mode, self.number_pool, self.deck_id, self.free_center
            )
            p["board"] = board
            p["marked"] = marked
            p["joined_round"] = self.round_id
            p["is_winner"] = False
            p["win_rank"] = None
            p["can_bingo"] = False
            p["winning_lines"] = []
            p["one_away"] = False
            p["missing_to_win"] = 4

    def get_urls(self) -> dict[str, str]:
        lan_ip = get_lan_ip()
        base_local = f"http://{lan_ip}:{self.port}"
        local_url = f"{base_local}/?code={self.round_code}"
        public_url = f"{self.public_url}/?code={self.round_code}" if self.public_url else ""
        return {
            "local_url": local_url,
            "public_url": public_url,
            "active_url": public_url or local_url,
            "round_code": self.round_code,
        }

    def host_snapshot(self) -> dict[str, Any]:
        one_away_players = [
            {"id": pid, "name": p["name"], "color": p["color"]}
            for pid, p in self.players.items()
            if p.get("one_away") and not p.get("is_winner")
        ]
        visible_history = (
            self.called_items[-self.history_limit :]
            if self.history_limit > 0
            else self.called_items
        )
        decks = load_all_decks()
        deck_summary = [
            {
                "id": d["id"],
                "title": d["title"],
                "description": d.get("description", ""),
                "count": len(d["items"]),
                "custom": bool(d.get("custom")),
            }
            for d in decks.values()
        ]
        return {
            "type": "host_state",
            "round_id": self.round_id,
            "round_code": self.round_code,
            "status": self.status,
            "mode": self.mode,
            "number_pool": self.number_pool,
            "deck_id": self.deck_id,
            "free_center": self.free_center,
            "win_mode": self.win_mode,
            "max_winners": self.max_winners,
            "spin_ms": self.spin_ms,
            "voice_id": self.voice_id,
            "voice_enabled": self.voice_enabled,
            "history_limit": self.history_limit,
            "hide_prompt_on_mobile": self.hide_prompt_on_mobile,
            "is_spinning": self.is_spinning,
            "current_item": self.current_item,
            "reveal_answer": self.reveal_answer,
            "called_items": visible_history,
            "total_called": len(self.called_items),
            "total_pool": len(self.pool_items),
            "remaining_count": len(self.remaining_items),
            "winners": self.winners,
            "player_count": len(self.players),
            "players_preview": [
                {
                    "id": pid,
                    "name": p["name"],
                    "color": p["color"],
                    "marked_count": sum(1 for r in range(4) for c in range(4) if p["marked"][r][c]),
                    "one_away": p.get("one_away", False),
                    "is_winner": p.get("is_winner", False),
                    "win_rank": p.get("win_rank"),
                }
                for pid, p in list(self.players.items())[-60:]
            ],
            "one_away_count": len(one_away_players),
            "one_away_players": one_away_players[:10],
            "urls": self.get_urls(),
            "decks": deck_summary,
        }

    def player_snapshot(self, player_id: str) -> dict[str, Any] | None:
        p = self.players.get(player_id)
        if not p:
            return None
        current_prompt = None
        if self.current_item and not self.hide_prompt_on_mobile:
            current_prompt = {
                "id": self.current_item["id"],
                "prompt": self.current_item["prompt"],
                "answer": self.current_item["answer"] if (self.mode == "numbers" or self.reveal_answer) else None,
            }
        return {
            "type": "player_state",
            "player_id": player_id,
            "name": p["name"],
            "color": p["color"],
            "round_id": self.round_id,
            "status": self.status,
            "mode": self.mode,
            "number_pool": self.number_pool,
            "win_mode": self.win_mode,
            "max_winners": self.max_winners,
            "hide_prompt_on_mobile": self.hide_prompt_on_mobile,
            "is_spinning": self.is_spinning,
            "current_prompt": current_prompt,
            "called_count": len(self.called_items),
            "total_pool": len(self.pool_items),
            "board": p["board"],
            "marked": p["marked"],
            "can_shuffle": (not self.is_spinning and len(self.called_items) == 0 and self.status != "ended"),
            "can_bingo": p.get("can_bingo", False),
            "winning_lines": p.get("winning_lines", []),
            "one_away": p.get("one_away", False),
            "is_winner": p.get("is_winner", False),
            "win_rank": p.get("win_rank"),
            "winners": self.winners,
        }


state = GameState()
app = FastAPI(title="Open House Hybrid Bingo")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


async def broadcast_host(payload: dict[str, Any] | None = None) -> None:
    msg = payload or state.host_snapshot()
    is_audio_event = msg.get("type") in ("item_revealed", "winner_announced", "replay_voice")
    if is_audio_event and state.primary_host_ws not in state.host_sockets:
        state.primary_host_ws = next(iter(state.host_sockets), None)
    dead: list[WebSocket] = []
    for ws in list(state.host_sockets):
        try:
            if is_audio_event:
                if ws is not state.primary_host_ws:
                    continue
                per_ws = dict(msg)
                per_ws["should_speak"] = True
                await ws.send_json(per_ws)
            else:
                await ws.send_json(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        state.host_sockets.discard(ws)
        if state.primary_host_ws is ws:
            state.primary_host_ws = next(iter(state.host_sockets), None)

    if (payload is None or msg.get("type") == "spin_started") and state.staff_sockets:
        dead_staff: list[WebSocket] = []
        for sws in list(state.staff_sockets):
            try:
                await sws.send_json(msg)
            except Exception:
                dead_staff.append(sws)
        for sws in dead_staff:
            state.staff_sockets.discard(sws)


async def send_to_player(player_id: str, payload: dict[str, Any]) -> None:
    sockets = state.player_sockets.get(player_id)
    if not sockets:
        return
    dead: list[WebSocket] = []
    for ws in list(sockets):
        try:
            await ws.send_json(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        sockets.discard(ws)


async def broadcast_all_players(extra_event: dict[str, Any] | None = None) -> None:
    for pid in list(state.player_sockets.keys()):
        if extra_event:
            await send_to_player(pid, extra_event)
        snap = state.player_snapshot(pid)
        if snap:
            await send_to_player(pid, snap)


async def broadcast_all(extra_player_event: dict[str, Any] | None = None) -> None:
    await broadcast_host()
    await broadcast_all_players(extra_player_event)


async def perform_draw() -> None:
    if state.status == "ended" or state.is_spinning:
        return
    if not state.remaining_items:
        state.status = "ended"
        await broadcast_all()
        return

    if state.status == "lobby":
        state.status = "playing"

    state.is_spinning = True
    state.reveal_answer = False
    chosen = state.remaining_items.pop(0)

    preview_pool = [it["prompt"] for it in random.sample(state.pool_items, min(14, len(state.pool_items)))]
    if chosen["prompt"] not in preview_pool:
        preview_pool.append(chosen["prompt"])

    await broadcast_host({
        "type": "spin_started",
        "duration_ms": state.spin_ms,
        "preview_prompts": preview_pool,
        "target_prompt": chosen["prompt"],
        "mode": state.mode,
    })
    await broadcast_all_players({
        "type": "spin_started",
        "duration_ms": state.spin_ms,
    })

    await asyncio.sleep(state.spin_ms / 1000.0)

    state.is_spinning = False
    state.current_item = chosen
    state.called_items.append(chosen)
    state.called_ids.add(chosen["id"])

    await broadcast_host({
        "type": "item_revealed",
        "item": chosen,
        "voice_id": state.voice_id,
        "voice_enabled": state.voice_enabled,
    })
    await broadcast_all()


@app.get("/health")
async def health_check():
    return {
        "ok": True,
        "players": len(state.players),
        "hosts": len(state.host_sockets),
        "round": state.round_id,
    }


@app.get("/")
async def root_player():
    return FileResponse(STATIC_DIR / "player.html")


@app.get("/host")
async def host_page():
    return FileResponse(STATIC_DIR / "host.html")


@app.get("/staff")
async def staff_page():
    return FileResponse(STATIC_DIR / "staff.html")


class StaffPinPayload(BaseModel):
    pin: str = ""


@app.post("/api/staff/verify")
async def staff_verify(payload: StaffPinPayload):
    if payload.pin.strip() != STAFF_PIN:
        raise HTTPException(status_code=403, detail="รหัส PIN ไม่ถูกต้องค่ะ")
    return {"ok": True, "state": state.host_snapshot()}


@app.post("/api/staff/rotate-code")
async def staff_rotate_code(payload: StaffPinPayload):
    if payload.pin.strip() != STAFF_PIN:
        raise HTTPException(status_code=403, detail="รหัส PIN ไม่ถูกต้องค่ะ")
    state.round_code = generate_round_code()
    await broadcast_host()
    return {"ok": True, "round_code": state.round_code, "urls": state.get_urls()}


@app.get("/api/qr.png")
async def get_qr(url: str = Query(default="")):
    target = url.strip() or state.get_urls()["active_url"]
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(target)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


async def synthesize_tts_bytes(text: str, voice: str) -> bytes | None:
    clean_text = text.strip()
    if not clean_text:
        return None
    cache_key = hashlib.sha1(f"{voice}:{clean_text}".encode("utf-8")).hexdigest()
    cache_file = AUDIO_CACHE_DIR / f"{cache_key}.mp3"
    if cache_file.exists() and cache_file.stat().st_size > 200:
        return cache_file.read_bytes()

    async def try_google() -> bytes | None:
        def _fetch() -> bytes:
            q = urllib.parse.quote(clean_text[:200])
            req = urllib.request.Request(
                f"https://translate.googleapis.com/translate_tts?ie=UTF-8&q={q}&tl=th&client=tw-ob",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                return resp.read()
        try:
            data = await asyncio.to_thread(_fetch)
            if data and len(data) > 200:
                return data
        except Exception:
            return None
        return None

    async def try_niwat() -> bytes | None:
        try:
            comm = edge_tts.Communicate(clean_text[:250], "th-TH-NiwatNeural")
            chunks = bytearray()
            async for ch in comm.stream():
                if ch["type"] == "audio":
                    chunks.extend(ch["data"])
            if len(chunks) > 200:
                return bytes(chunks)
        except Exception:
            return None
        return None

    data = await (try_niwat() if voice == "male" else try_google())
    if not data:
        data = await (try_google() if voice == "male" else try_niwat())

    if data:
        cache_file.write_bytes(data)
        return data
    return None


@app.get("/api/tts")
async def tts_endpoint(text: str = Query(...), voice: str = Query("female")):
    audio = await synthesize_tts_bytes(text, voice)
    if not audio:
        return JSONResponse({"fallback": "browser", "text": text}, status_code=503)
    return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.post("/api/tts/precache")
async def precache_tts(voice: str = Query("female")):
    phrases = [it.get("speech") or it.get("prompt", "") for it in state.pool_items] + [
        "บิงโก! ยินดีด้วยกับผู้ชนะค่ะ",
        "เริ่มเกมบิงโกได้เลยค่ะ",
    ]
    phrases = [p for p in phrases if p]
    cached = 0
    failed = 0
    sem = asyncio.Semaphore(5)

    async def worker(phrase: str) -> None:
        nonlocal cached, failed
        async with sem:
            res = await synthesize_tts_bytes(phrase, voice)
            if res:
                cached += 1
            else:
                failed += 1

    await asyncio.gather(*(worker(p) for p in phrases))
    return {"total": len(phrases), "cached": cached, "failed": failed}


class HostSettingsPayload(BaseModel):
    mode: str | None = None
    number_pool: int | None = None
    deck_id: str | None = None
    free_center: bool | None = None
    win_mode: str | None = None
    max_winners: int | None = None
    spin_ms: int | None = None
    voice_id: str | None = None
    voice_enabled: bool | None = None
    history_limit: int | None = None
    hide_prompt_on_mobile: bool | None = None


@app.post("/api/host/settings")
async def update_settings(payload: HostSettingsPayload):
    needs_rebuild = False
    if payload.mode in ("numbers", "quiz") and payload.mode != state.mode:
        state.mode = payload.mode
        needs_rebuild = True
    if payload.number_pool in (24, 40, 60) and payload.number_pool != state.number_pool:
        state.number_pool = payload.number_pool
        needs_rebuild = True
    if payload.deck_id is not None and payload.deck_id != state.deck_id:
        state.deck_id = payload.deck_id
        needs_rebuild = True
    if payload.free_center is not None and payload.free_center != state.free_center:
        state.free_center = payload.free_center
        needs_rebuild = True
    if payload.win_mode in ("1line", "2lines", "full"):
        state.win_mode = payload.win_mode
    if payload.max_winners is not None:
        state.max_winners = max(1, min(10, payload.max_winners))
    if payload.spin_ms is not None:
        state.spin_ms = max(800, min(5000, payload.spin_ms))
    if payload.voice_id in ("female", "male"):
        state.voice_id = payload.voice_id
    if payload.voice_enabled is not None:
        state.voice_enabled = payload.voice_enabled
    if payload.history_limit in (0, 3):
        state.history_limit = payload.history_limit
    if payload.hide_prompt_on_mobile is not None:
        state.hide_prompt_on_mobile = payload.hide_prompt_on_mobile

    if needs_rebuild:
        state.to_lobby()
    else:
        # Re-evaluate player win eligibility if win_mode changed
        for p in state.players.values():
            won, lines, missing = check_win(p["marked"], state.win_mode)
            p["can_bingo"] = won and not p["is_winner"]
            p["winning_lines"] = [[list(pt) for pt in ln] for ln in lines]
            p["one_away"] = (missing == 1) and not won and not p["is_winner"]
            p["missing_to_win"] = missing

    await broadcast_all()
    return {"ok": True}


class DeckPayload(BaseModel):
    deck_id: str
    title: str
    description: str = ""
    raw_lines: str


@app.get("/api/decks/{deck_id}")
async def get_deck_detail(deck_id: str):
    decks = load_all_decks()
    if deck_id not in decks:
        raise HTTPException(status_code=404, detail="Deck not found")
    return decks[deck_id]


@app.post("/api/decks")
async def create_or_update_deck(payload: DeckPayload):
    items: list[dict[str, str]] = []
    for line in payload.raw_lines.splitlines():
        line = line.strip()
        if not line:
            continue
        sep = "|" if "|" in line else ("\t" if "\t" in line else (","))
        if sep in line:
            parts = line.split(sep)
            prompt = parts[0].strip()
            answer = parts[1].strip() if len(parts) > 1 else ""
            speech = parts[2].strip() if len(parts) > 2 else prompt
            if prompt and answer:
                items.append({"prompt": prompt, "answer": answer, "speech": speech})
    try:
        deck = save_custom_deck(payload.deck_id, payload.title, payload.description, items)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    state.mode = "quiz"
    state.deck_id = deck["id"]
    state.to_lobby()
    await broadcast_all()
    return {"ok": True, "deck": deck}


@app.delete("/api/decks/{deck_id}")
async def remove_deck(deck_id: str):
    deleted = delete_custom_deck(deck_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Cannot delete preset or missing deck")
    if state.deck_id == deck_id:
        state.deck_id = "math_quick"
        state.to_lobby()
    await broadcast_all()
    return {"ok": True}


@app.post("/api/host/start")
async def host_start_game():
    if state.status == "ended":
        state.new_round(reset_players=False)
    elif state.status == "lobby":
        state.status = "playing"
    await broadcast_all({"type": "round_started", "round_id": state.round_id})
    return {"ok": True}


@app.post("/api/host/draw")
async def host_draw_next():
    if state.is_spinning:
        return {"ok": False, "reason": "spinning"}
    if state.status == "ended":
        return {"ok": False, "reason": "ended"}
    if not state.remaining_items:
        state.status = "ended"
        await broadcast_all()
        return {"ok": False, "reason": "empty"}
    state.spin_task = asyncio.create_task(perform_draw())
    return {"ok": True}


@app.post("/api/host/reveal")
async def host_toggle_reveal():
    if state.current_item:
        state.reveal_answer = not state.reveal_answer
        await broadcast_all()
    return {"ok": True, "reveal_answer": state.reveal_answer}


@app.post("/api/host/replay-voice")
async def host_replay_voice():
    if not state.current_item or state.is_spinning:
        return {"ok": False, "reason": "no_item"}
    await broadcast_host({
        "type": "replay_voice",
        "item": state.current_item,
    })
    return {"ok": True}


@app.post("/api/host/new-round")
async def host_new_round(reset_players: bool = Query(True)):
    state.new_round(reset_players=reset_players)
    if reset_players:
        await broadcast_all({
            "type": "kicked_reset",
            "message": "เริ่มรอบใหม่แล้ว! กรุณาสแกน QR Code รอบใหม่ที่หน้าบูธเพื่อเข้าเล่นค่ะ",
        })
    else:
        await broadcast_all({"type": "round_started", "round_id": state.round_id})
    return {"ok": True, "round_id": state.round_id, "round_code": state.round_code}


@app.post("/api/host/set-public-url")
async def set_public_url(url: str = Query("")):
    state.public_url = url.strip()
    await broadcast_host()
    return {"ok": True, "urls": state.get_urls()}


class JoinPayload(BaseModel):
    player_id: str | None = None
    name: str
    color: str = "#2563EB"
    room_code: str = ""


@app.post("/api/player/join")
async def player_join(payload: JoinPayload):
    name = payload.name.strip()[:24]
    if not name:
        raise HTTPException(status_code=400, detail="กรุณาใส่ชื่อเล่นก่อนเข้าเล่นค่ะ")

    submitted_code = payload.room_code.strip().upper()
    if submitted_code != state.round_code:
        raise HTTPException(
            status_code=403,
            detail="QR Code หรือรหัสรอบไม่ถูกต้อง / หมดอายุแล้ว กรุณาสแกน QR Code รอบใหม่ที่หน้าบูธค่ะ",
        )

    pid = (payload.player_id or "").strip()
    if pid and pid in state.players:
        p = state.players[pid]
        p["name"] = name
        p["color"] = payload.color or p["color"]
        await broadcast_host()
        return state.player_snapshot(pid)

    pid = pid or uuid.uuid4().hex[:12]
    board, marked = generate_board(
        state.mode, state.number_pool, state.deck_id, state.free_center
    )
    state.players[pid] = {
        "name": name,
        "color": payload.color or "#2563EB",
        "board": board,
        "marked": marked,
        "joined_round": state.round_id,
        "is_winner": False,
        "win_rank": None,
        "can_bingo": False,
        "winning_lines": [],
        "one_away": False,
        "missing_to_win": 4,
    }
    await broadcast_host()
    return state.player_snapshot(pid)


class ShufflePayload(BaseModel):
    player_id: str


@app.post("/api/player/shuffle")
async def player_shuffle_board(payload: ShufflePayload):
    p = state.players.get(payload.player_id)
    if not p:
        raise HTTPException(status_code=404, detail="ไม่พบผู้เล่น กรุณาเข้าร่วมใหม่อีกครั้ง")
    if state.is_spinning or len(state.called_items) > 0 or state.status == "ended":
        return {"ok": False, "message": "เริ่มสุ่มแต้มแล้ว เปลี่ยนกระดานไม่ได้แล้วนะคะ!"}

    board, marked = generate_board(
        state.mode, state.number_pool, state.deck_id, state.free_center
    )
    p["board"] = board
    p["marked"] = marked
    p["is_winner"] = False
    p["win_rank"] = None
    p["can_bingo"] = False
    p["winning_lines"] = []
    p["one_away"] = False
    p["missing_to_win"] = 4
    return {"ok": True, "snapshot": state.player_snapshot(payload.player_id)}


class TapPayload(BaseModel):
    player_id: str
    r: int
    c: int


@app.post("/api/player/tap")
async def player_tap(payload: TapPayload):
    p = state.players.get(payload.player_id)
    if not p:
        raise HTTPException(status_code=404, detail="ไม่พบผู้เล่น กรุณาเข้าร่วมใหม่อีกครั้ง")
    if state.status != "playing":
        return {"ok": False, "code": "not_playing", "message": "รอพิธีกรกดเริ่มเกมหรือรอบใหม่ก่อนนะคะ"}
    if state.is_spinning:
        return {"ok": False, "code": "spinning", "message": "รอวงล้อหยุดก่อนนะ!"}
    if not (0 <= payload.r < 4 and 0 <= payload.c < 4):
        raise HTTPException(status_code=400, detail="ช่องไม่ถูกต้อง")

    cell = p["board"][payload.r][payload.c]
    if cell.get("is_free") or p["marked"][payload.r][payload.c]:
        return {"ok": True, "already": True, "snapshot": state.player_snapshot(payload.player_id)}

    # RULE A1: Only allow tapping if this item has already been called!
    if cell["id"] not in state.called_ids:
        return {
            "ok": False,
            "code": "uncalled",
            "r": payload.r,
            "c": payload.c,
            "message": "ยังไม่ออกนะ! มองจอใหญ่ก่อนแล้วค่อยกด",
        }

    p["marked"][payload.r][payload.c] = True
    won, lines, missing = check_win(p["marked"], state.win_mode)
    p["can_bingo"] = won and not p["is_winner"]
    p["winning_lines"] = [[list(pt) for pt in ln] for ln in lines]
    p["one_away"] = (missing == 1) and not won and not p["is_winner"]
    p["missing_to_win"] = missing

    await broadcast_host()
    return {
        "ok": True,
        "r": payload.r,
        "c": payload.c,
        "can_bingo": p["can_bingo"],
        "snapshot": state.player_snapshot(payload.player_id),
    }


class BingoPayload(BaseModel):
    player_id: str


@app.post("/api/player/bingo")
async def player_claim_bingo(payload: BingoPayload):
    p = state.players.get(payload.player_id)
    if not p:
        raise HTTPException(status_code=404, detail="ไม่พบผู้เล่น")
    if p.get("is_winner"):
        return {"ok": True, "winner": next((w for w in state.winners if w["player_id"] == payload.player_id), None)}
    if state.status != "playing":
        return {"ok": False, "message": "รอบนี้จบแล้ว รอรอบใหม่นะคะ!"}

    # Re-verify every marked cell is actually in called_ids (or FREE)
    verified_marked = [[False for _ in range(4)] for _ in range(4)]
    for r in range(4):
        for c in range(4):
            cell = p["board"][r][c]
            if p["marked"][r][c] and (cell.get("is_free") or cell["id"] in state.called_ids):
                verified_marked[r][c] = True

    won, lines, _ = check_win(verified_marked, state.win_mode)
    if not won:
        return {"ok": False, "message": "ยังไม่ครบแถวตามกติกา ลองเช็กอีกทีนะ!"}

    rank = len(state.winners) + 1
    winner_entry = {
        "rank": rank,
        "player_id": payload.player_id,
        "name": p["name"],
        "color": p["color"],
        "called_count_at_win": len(state.called_items),
        "timestamp": time.time(),
    }
    state.winners.append(winner_entry)
    p["is_winner"] = True
    p["win_rank"] = rank
    p["can_bingo"] = False
    p["one_away"] = False

    if len(state.winners) >= state.max_winners:
        state.status = "ended"

    await broadcast_host({
        "type": "winner_announced",
        "winner": winner_entry,
        "voice_id": state.voice_id,
        "voice_enabled": state.voice_enabled,
    })
    await broadcast_all({
        "type": "winner_announced",
        "winner": winner_entry,
    })
    return {"ok": True, "winner": winner_entry, "snapshot": state.player_snapshot(payload.player_id)}


@app.websocket("/ws/host")
async def ws_host(ws: WebSocket):
    await ws.accept()
    state.host_sockets.add(ws)
    state.primary_host_ws = ws
    try:
        await ws.send_json(state.host_snapshot())
        while True:
            txt = await ws.receive_text()
            if txt == "claim_audio":
                state.primary_host_ws = ws
    except WebSocketDisconnect:
        state.host_sockets.discard(ws)
        if state.primary_host_ws is ws:
            state.primary_host_ws = next(iter(state.host_sockets), None)
    except Exception:
        state.host_sockets.discard(ws)
        if state.primary_host_ws is ws:
            state.primary_host_ws = next(iter(state.host_sockets), None)


@app.websocket("/ws/staff")
async def ws_staff(ws: WebSocket, pin: str = Query("")):
    if pin.strip() != STAFF_PIN:
        await ws.close(code=1008)
        return
    await ws.accept()
    state.staff_sockets.add(ws)
    try:
        await ws.send_json(state.host_snapshot())
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        state.staff_sockets.discard(ws)
    except Exception:
        state.staff_sockets.discard(ws)


@app.websocket("/ws/player/{player_id}")
async def ws_player(ws: WebSocket, player_id: str):
    await ws.accept()
    state.player_sockets.setdefault(player_id, set()).add(ws)
    try:
        snap = state.player_snapshot(player_id)
        if snap:
            await ws.send_json(snap)
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        state.player_sockets.get(player_id, set()).discard(ws)
    except Exception:
        state.player_sockets.get(player_id, set()).discard(ws)
