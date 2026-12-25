"""Dayroll's local web server: serves the UI and a small JSON API. Bound to 127.0.0.1 only.

Every change request must carry the `X-Dayroll: 1` header (a browser won't let another website
send it without permission) and the Host header must be local (blocks DNS-rebinding tricks).
"""
import logging
import os
import re
import subprocess
import sys
import threading
import traceback
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import clip as clip_model
from . import events, sweep
from .config import DEFAULT_TIMEZONE, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS, thumbs_dir
from .dates import parse_filename_date
from .scanner import list_media
from .tools import exiftool_install_help, find_exiftool, find_ffmpeg

log = logging.getLogger(__name__)
STATIC = Path(__file__).resolve().parent.parent / "static"
SHA1 = re.compile(r"^[0-9a-f]{40}$")
SAFE_ID = re.compile(r"^[0-9a-z-]{1,64}$")
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})
CHANGE_HEADER = "x-dayroll"
PICKER_SCRIPT = (
    "import tkinter as tk\nfrom tkinter import filedialog\n"
    "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
    "print(filedialog.askdirectory(title='Choose a folder for Dayroll', mustexist=True) or '', end='')\n"
)
KNOWN_ERRORS = (events.EventError, sweep.SweepError, ValueError, RuntimeError, OSError)


class Jobs:
    """Background work (scans, stamping, downloads) with progress the UI polls."""

    def __init__(self) -> None:
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()

    def start(self, work: Callable[[Callable[[str, int, int], None]], dict]) -> str:
        job_id = uuid.uuid4().hex
        with self._lock:
            self._jobs[job_id] = {"id": job_id, "phase": "Starting", "done": 0, "total": 0,
                                  "finished": False, "error": None, "result": None}

        def progress(phase: str, done: int, total: int) -> None:
            with self._lock:
                self._jobs[job_id].update(phase=phase, done=done, total=total)

        def run() -> None:
            try:
                update = {"result": work(progress)}
            except KNOWN_ERRORS as err:
                log.warning("Job failed: %s", err)
                update = {"error": str(err) or "Something went wrong."}
            except Exception:  # noqa: BLE001 - last line of defence, logged with full detail
                log.error("Job crashed:\n%s", traceback.format_exc())
                update = {"error": "Something unexpected went wrong. Details are in the Dayroll console window."}
            with self._lock:
                self._jobs[job_id].update(update, finished=True)

        threading.Thread(target=run, daemon=True).start()
        return job_id

    def get(self, job_id: str) -> dict:
        with self._lock:
            if job_id not in self._jobs:
                raise HTTPException(404, "That job doesn't exist.")
            return dict(self._jobs[job_id])


class FolderBody(BaseModel):
    path: str = Field(max_length=1000)
    recursive: bool = False


class NewEventBody(BaseModel):
    folder: str = Field(max_length=1000)
    name: str = Field("", max_length=200)
    sort_method: str = Field(max_length=20)
    date: str = Field(max_length=10)
    start: str = Field(max_length=8)
    end: str = Field(max_length=8)
    timezone: str = Field(DEFAULT_TIMEZONE, max_length=64)
    recursive: bool = False


class MoveBody(BaseModel):
    index: int = Field(ge=0)
    target: str = Field(max_length=10)


class DedupeBody(BaseModel):
    folders: list[str] = Field(min_length=1, max_length=50)


class ConfirmBody(BaseModel):
    group: int = Field(ge=0)
    keep: str = Field(max_length=10)


def open_in_explorer(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(path))  # noqa: S606 - a folder Dayroll made or the user chose
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def media_response(path: Path) -> Response:
    if not path.is_file():
        raise HTTPException(404, "That file isn't there any more.")
    converted = sweep.display_image(path)
    if converted is not None:
        return Response(converted, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
    return FileResponse(path, headers={"Cache-Control": "no-store"})


def folder_summary(path: str, recursive: bool) -> dict:
    root = Path(path or "")
    if not path or not root.is_dir():
        raise HTTPException(400, "That folder doesn't exist.")
    files = list_media(root, recursive)
    photos = sum(1 for f in files if f.suffix.lower() in IMAGE_EXTENSIONS)
    videos = sum(1 for f in files if f.suffix.lower() in VIDEO_EXTENSIONS)
    parsed = (parse_filename_date(f.name) for f in files)
    dates = [d.value.date() if isinstance(d.value, datetime) else d.value for d in parsed if d]
    suggested = max(set(dates), key=dates.count).isoformat() if dates else None
    return {"path": str(root.resolve()), "name": root.name, "photos": photos, "videos": videos,
            "suggested_date": suggested}


def _general_routes(app: FastAPI, jobs: Jobs, tools: dict) -> None:
    @app.get("/api/status")
    def status() -> dict:
        return {
            "exiftool": bool(tools["exiftool"]), "ffmpeg": bool(tools["ffmpeg"]),
            "exiftool_help": None if tools["exiftool"] else exiftool_install_help(),
            "model": {"installed": clip_model.is_installed(), "bytes": clip_model.DOWNLOAD_BYTES},
            "timezone": DEFAULT_TIMEZONE,
        }

    @app.post("/api/pick-folder")
    def pick_folder() -> dict:
        env = os.environ | {"PYTHONIOENCODING": "utf-8"}
        done = subprocess.run([sys.executable, "-c", PICKER_SCRIPT], capture_output=True, text=True,
                              encoding="utf-8", env=env, timeout=600)
        chosen = done.stdout.strip()
        return {"path": str(Path(chosen)) if chosen else None}

    @app.post("/api/folder-summary")
    def summary(body: FolderBody) -> dict:
        return folder_summary(body.path, body.recursive)

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str) -> dict:
        return jobs.get(job_id)

    @app.post("/api/model/download")
    def download_model() -> dict:
        def work(progress):
            return {"folder": str(clip_model.download(lambda d, t: progress("Downloading the AI model", d, t)))}

        return {"job": jobs.start(work)}

    @app.get("/thumbs/{name}")
    def thumb(name: str) -> FileResponse:
        sha1 = name.removesuffix(".jpg")
        if not SHA1.match(sha1) or not (thumbs_dir() / f"{sha1}.jpg").is_file():
            raise HTTPException(404, "No preview.")
        return FileResponse(thumbs_dir() / f"{sha1}.jpg", media_type="image/jpeg",
                            headers={"Cache-Control": "max-age=86400"})


def _event_routes(app: FastAPI, jobs: Jobs, tools: dict) -> None:
    def need_exiftool() -> str:
        if not tools["exiftool"]:
            raise HTTPException(503, "exiftool isn't installed. " + exiftool_install_help())
        return tools["exiftool"]

    def event_or_404(event_id: str) -> dict:
        try:
            return events.load(event_id)
        except events.EventError as err:
            raise HTTPException(404, str(err)) from err

    @app.get("/api/events")
    def list_events() -> list[dict]:
        return events.list_events()

    @app.post("/api/events")
    def create_event(body: NewEventBody) -> dict:
        exif = need_exiftool()
        try:
            event = events.save(events.new_event(body.folder, body.name, body.sort_method, body.date,
                                                 body.start, body.end, body.timezone, body.recursive))
        except events.EventError as err:
            raise HTTPException(400, str(err)) from err
        job_id = jobs.start(lambda p: {"event": events.run_scan(event, exif, tools["ffmpeg"], p)["id"]})
        return {"event": event["id"], "job": job_id}

    @app.get("/api/events/{event_id}")
    def get_event(event_id: str) -> dict:
        return event_or_404(event_id)

    @app.put("/api/events/{event_id}/board")
    async def put_board(event_id: str, request: Request) -> dict:
        board = await request.json()
        if not isinstance(board, dict):
            raise HTTPException(400, "Bad board.")
        try:
            saved = events.apply_board(event_or_404(event_id), board)
        except events.EventError as err:
            raise HTTPException(400, str(err)) from err
        return {"saved": True, "left_out": saved["left_out"]}

    @app.post("/api/events/{event_id}/preview")
    def preview(event_id: str) -> dict:
        return events.preview(event_or_404(event_id))

    @app.post("/api/events/{event_id}/stamp")
    def stamp(event_id: str) -> dict:
        exif = need_exiftool()
        event = event_or_404(event_id)
        if event["status"] != "review":
            raise HTTPException(400, "This event was already written.")
        return {"job": jobs.start(lambda p: events.stamp(event, exif, p)["result"])}

    @app.post("/api/events/{event_id}/open")
    def open_output(event_id: str) -> dict:
        output = (event_or_404(event_id).get("result") or {}).get("output")
        if not output or not Path(output).is_dir():
            raise HTTPException(404, "The output folder isn't there.")
        open_in_explorer(Path(output))
        return {"opened": True}

    @app.get("/api/events/{event_id}/files/{file_id}")
    def view_file(event_id: str, file_id: str) -> Response:
        record = next((f for f in event_or_404(event_id)["files"] if f["id"] == file_id), None)
        if record is None:
            raise HTTPException(404, "That file isn't part of this event.")
        return media_response(Path(record["path"]))


def _sweep_routes(app: FastAPI, jobs: Jobs) -> None:
    sort_sessions: dict[str, sweep.SortSession] = {}
    dedupe_sessions: dict[str, sweep.DedupeSession] = {}

    def sort_or_404(session_id: str) -> sweep.SortSession:
        if not SAFE_ID.match(session_id) or session_id not in sort_sessions:
            raise HTTPException(404, "That PhotoSweep session has ended. Please choose the folder again.")
        return sort_sessions[session_id]

    def dedupe_or_404(session_id: str) -> sweep.DedupeSession:
        if not SAFE_ID.match(session_id) or session_id not in dedupe_sessions:
            raise HTTPException(404, "That Dedupe scan has ended. Please scan again.")
        return dedupe_sessions[session_id]

    def attempt(action: Callable[[], dict], status: int = 400) -> dict:
        try:
            return action()
        except sweep.SweepError as err:
            raise HTTPException(status, str(err)) from err

    @app.post("/api/sweep/open")
    def sweep_open(body: FolderBody) -> dict:
        session = attempt(lambda: sweep.open_sort(body.path))
        sort_sessions[session.id] = session
        return session.summary()

    @app.get("/api/sweep/{session_id}/media/{index}")
    def sweep_media(session_id: str, index: int) -> Response:
        return media_response(attempt(lambda: sort_or_404(session_id).path_of(index), 404))

    @app.post("/api/sweep/{session_id}/move")
    def sweep_move(session_id: str, body: MoveBody) -> dict:
        return attempt(lambda: sort_or_404(session_id).move(body.index, body.target))

    @app.post("/api/sweep/{session_id}/undo")
    def sweep_undo(session_id: str) -> dict:
        return attempt(lambda: sort_or_404(session_id).undo_last())

    @app.post("/api/sweep/{session_id}/open-folder")
    def sweep_open_folder(session_id: str) -> dict:
        open_in_explorer(sort_or_404(session_id).folder)
        return {"opened": True}

    @app.post("/api/dedupe/scan")
    def dedupe_scan(body: DedupeBody) -> dict:
        def work(progress):
            session = sweep.scan_dedupe(body.folders, progress)
            dedupe_sessions[session.id] = session
            return {"session": session.id, "groups": session.groups, "count": len(session.items)}

        return {"job": jobs.start(work)}

    @app.post("/api/dedupe/{session_id}/confirm")
    def dedupe_confirm(session_id: str, body: ConfirmBody) -> dict:
        return attempt(lambda: sweep.confirm_group(dedupe_or_404(session_id), body.group, body.keep))

    @app.get("/api/dedupe/{session_id}/view/{item_id}")
    def dedupe_view(session_id: str, item_id: str) -> Response:
        item = dedupe_or_404(session_id).items.get(item_id)
        if item is None:
            raise HTTPException(404, "Not found.")
        return media_response(item.path)


def create_app(exiftool: str | None = None, ffmpeg: str | None = None) -> FastAPI:
    app = FastAPI(title="Dayroll", docs_url=None, redoc_url=None, openapi_url=None)
    jobs = Jobs()
    tools = {"exiftool": exiftool if exiftool is not None else find_exiftool(),
             "ffmpeg": ffmpeg if ffmpeg is not None else find_ffmpeg()}

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]")
        if host not in LOCAL_HOSTS:
            return JSONResponse({"detail": "Dayroll only answers on this computer."}, status_code=403)
        if request.method not in {"GET", "HEAD"} and request.headers.get(CHANGE_HEADER) != "1":
            return JSONResponse({"detail": "Missing Dayroll header."}, status_code=403)
        return await call_next(request)

    _general_routes(app, jobs, tools)
    _event_routes(app, jobs, tools)
    _sweep_routes(app, jobs)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
