"""API tests through FastAPI's test client, always as http://127.0.0.1 like the real browser."""
import time

import pytest
from fastapi.testclient import TestClient

from conftest import make_jpeg
from eventsorter import clip as clip_model
from eventsorter.server import create_app

HEADERS = {"X-Dayroll": "1"}


@pytest.fixture
def client(exiftool, ffmpeg, monkeypatch):
    monkeypatch.setattr(clip_model, "is_installed", lambda folder=None: False)
    return TestClient(create_app(exiftool, ffmpeg), base_url="http://127.0.0.1")


def wait(client, job_id, limit=60):
    deadline = time.time() + limit
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["finished"]:
            return job
        time.sleep(0.1)
    raise AssertionError("job didn't finish")


def test_home_page_and_status(client):
    assert "Dayroll" in client.get("/").text
    status = client.get("/api/status").json()
    assert status["exiftool"] and status["model"]["installed"] is False
    assert status["model"]["bytes"] == clip_model.DOWNLOAD_BYTES


def test_changes_need_the_dayroll_header(client, tmp_path):
    assert client.post("/api/folder-summary", json={"path": str(tmp_path)}).status_code == 403
    assert client.post("/api/folder-summary", json={"path": str(tmp_path)}, headers=HEADERS).status_code == 200


def test_requests_for_other_hosts_are_refused(exiftool, ffmpeg):
    evil = TestClient(create_app(exiftool, ffmpeg), base_url="http://attacker.example")
    assert evil.get("/api/status").status_code == 403


def test_thumbnail_names_are_validated(client):
    assert client.get("/thumbs/..%2F..%2Fsecret.jpg").status_code == 404
    assert client.get("/thumbs/" + "0" * 40 + ".jpg").status_code == 404


def test_folder_summary_counts_and_suggests_a_date(client, tmp_path):
    make_jpeg(tmp_path / "IMG_20261213_140000.jpg")
    make_jpeg(tmp_path / "IMG-20261213-WA0001.jpg")
    summary = client.post("/api/folder-summary", json={"path": str(tmp_path)}, headers=HEADERS).json()
    assert (summary["photos"], summary["videos"], summary["suggested_date"]) == (2, 0, "2026-12-13")
    bad = client.post("/api/folder-summary", json={"path": str(tmp_path / "nope")}, headers=HEADERS)
    assert bad.status_code == 400


def test_event_flow_through_the_api(client, tmp_path):
    folder = tmp_path / "Lunch"
    folder.mkdir()
    for n, color in enumerate([(200, 60, 60), (205, 65, 60), (60, 60, 200)]):
        make_jpeg(folder / f"IMG_20261213_12000{n}.jpg", color=color)
    body = {"folder": str(folder), "name": "Lunch", "sort_method": "similarity",
            "date": "2026-12-13", "start": "12:00", "end": "13:00"}
    created = client.post("/api/events", json=body, headers=HEADERS).json()
    job = wait(client, created["job"])
    assert job["error"] is None, job
    event_id = created["event"]
    event = client.get(f"/api/events/{event_id}").json()
    assert event["status"] == "review"
    assert client.get(f"/api/events/{event_id}/files/{event['files'][0]['id']}").status_code == 200
    assert client.get(f"/api/events/{event_id}/files/f9999").status_code == 404

    board = {"groups": event["groups"], "left_out": [], "timezone": "Asia/Kuala_Lumpur"}
    assert client.put(f"/api/events/{event_id}/board", json=board, headers=HEADERS).json()["saved"]
    broken = {"groups": [], "left_out": []}
    assert client.put(f"/api/events/{event_id}/board", json=broken, headers=HEADERS).status_code == 400

    preview = client.post(f"/api/events/{event_id}/preview", headers=HEADERS).json()
    assert preview["ok"] and preview["photos"] == 3
    stamp = wait(client, client.post(f"/api/events/{event_id}/stamp", headers=HEADERS).json()["job"])
    assert stamp["error"] is None and stamp["result"]["photos"] == 3
    assert client.post(f"/api/events/{event_id}/stamp", headers=HEADERS).status_code == 400
    assert any(e["id"] == event_id for e in client.get("/api/events").json())


def test_unknown_event_is_404(client):
    assert client.get("/api/events/does-not-exist").status_code == 404
    assert client.get("/api/events/..%2F..%2Fwindows").status_code == 404


def test_create_event_validation_message(client, tmp_path):
    body = {"folder": str(tmp_path / "nope"), "sort_method": "similarity",
            "date": "2026-12-13", "start": "12:00", "end": "13:00"}
    response = client.post("/api/events", json=body, headers=HEADERS)
    assert response.status_code == 400 and "folder" in response.json()["detail"]


def test_photosweep_through_the_api(client, tmp_path):
    make_jpeg(tmp_path / "a.jpg")
    make_jpeg(tmp_path / "b.jpg", color=(1, 200, 3))
    session = client.post("/api/sweep/open", json={"path": str(tmp_path)}, headers=HEADERS).json()
    sid = session["id"]
    assert [f["name"] for f in session["files"]] == ["a.jpg", "b.jpg"]
    assert client.get(f"/api/sweep/{sid}/media/0").status_code == 200
    moved = client.post(f"/api/sweep/{sid}/move", json={"index": 0, "target": "delete"}, headers=HEADERS)
    assert moved.json()["remaining"] == 1 and (tmp_path / "delete" / "a.jpg").is_file()
    assert client.post(f"/api/sweep/{sid}/move", json={"index": 0, "target": "keep"},
                       headers=HEADERS).status_code == 400
    assert client.post(f"/api/sweep/{sid}/undo", headers=HEADERS).json()["index"] == 0
    assert (tmp_path / "a.jpg").is_file()
    assert client.get("/api/sweep/nope/media/0").status_code == 404


def test_dedupe_through_the_api(client, tmp_path):
    make_jpeg(tmp_path / "a.jpg")
    (tmp_path / "b.jpg").write_bytes((tmp_path / "a.jpg").read_bytes())
    started = client.post("/api/dedupe/scan", json={"folders": [str(tmp_path)]}, headers=HEADERS).json()
    result = wait(client, started["job"])["result"]
    assert len(result["groups"]) == 1
    sid, group = result["session"], result["groups"][0]
    assert client.get(f"/api/dedupe/{sid}/view/{group['suggested']}").status_code == 200
    done = client.post(f"/api/dedupe/{sid}/confirm", json={"group": 0, "keep": group["suggested"]},
                       headers=HEADERS).json()
    assert done["moved"] == 1 and len(list((tmp_path / "delete").iterdir())) == 1
