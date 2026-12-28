"""Support: website form, conversations with replies and files, the hub inbox,
stats, statuses, and the log summary people can attach."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def hub(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api import admin_panel, support
    from app.config import settings
    from app.registry_db import init_registry_db
    from app.registry_models import GlobalUser
    from app.services import platform_mail
    init_registry_db()
    support._recent.clear()
    monkeypatch.setenv("CHIRP_IS_SUPPORT_HUB", "1")
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    mails = []
    monkeypatch.setattr(platform_mail, "global_admin_emails", lambda: ["boss@example.com"])
    monkeypatch.setattr(platform_mail, "send_platform_email", lambda to, subject, *a, **k: mails.append((to, subject, a[3])) or True)
    app = FastAPI()
    app.include_router(support.router, prefix="/api/v1/support")
    app.include_router(support.admin_router, prefix="/api/v1/admin/support")
    app.dependency_overrides[admin_panel.get_current_global_admin] = lambda: GlobalUser(id="a", username="boss", hashed_pw="x", is_global_admin=True)
    return TestClient(app), mails, support


def test_website_form_still_works(hub):
    c, mails, support = hub
    assert c.post("/api/v1/support", json={"message": "hi"}).status_code == 400
    assert c.post("/api/v1/support", json={"message": "Please add dark mode maps"}).status_code == 400  # no way to reply
    assert c.post("/api/v1/support", json={"message": "spam spam", "website": "x"}).json() == {"ok": True}
    r = c.post("/api/v1/support", json={"kind": "feature", "name": "Ada", "email": "ada@example.com",
                                        "message": "Please add a moth mode", "page": "support"})
    assert r.status_code == 201 and r.json()["token"]
    assert mails[0][0] == ["boss@example.com"] and "feature idea" in mails[0][1] and "moth mode" in mails[0][2]
    support._recent.clear()
    assert c.post("/api/v1/support", json={"kind": "testflight", "message": "TestFlight request for: iPad"}).status_code == 400
    assert c.post("/api/v1/support", json={"kind": "testflight", "email": "bo@example.com", "message": "TestFlight request for: iPhone"}).status_code == 201


def test_conversation_with_replies_files_and_statuses(hub):
    c, mails, support = hub
    r = c.post("/api/v1/support/threads", data={"kind": "problem", "message": "My Pi stopped uploading at 3 am",
                                                "email": "zed@example.com", "origin": "https://birds.example.net", "app_version": "0.6.7.d"},
               files=[("files", ("server.log", b"WARNING something odd", "text/plain")), ("files", ("pic.png", b"\x89PNG..", "image/png"))])
    assert r.status_code == 201, r.text
    tid, tok = r.json()["id"], r.json()["token"]
    t = c.get(f"/api/v1/support/threads/{tid}", params={"token": tok}).json()
    assert t["status"] == "open" and [a["name"] for a in t["messages"][0]["attachments"]] == ["server.log", "pic.png"]
    fid = t["messages"][0]["attachments"][0]["id"]
    assert c.get(f"/api/v1/support/threads/{tid}/files/{fid}", params={"token": tok}).content == b"WARNING something odd"
    assert c.get(f"/api/v1/support/threads/{tid}", params={"token": "wrong"}).status_code == 404
    assert c.get(f"/api/v1/support/threads/{tid}/files/{fid}", params={"token": "wrong"}).status_code == 404
    bad = c.post("/api/v1/support/threads", data={"message": "virus please", "email": "x@example.com"},
                 files=[("files", ("x.exe", b"MZ", "application/octet-stream"))])
    assert bad.status_code == 400

    # inbox: filters, unread, search
    inbox = c.get("/api/v1/admin/support", params={"status": "open", "kind": "problem", "q": "3 am"}).json()
    item = next(i for i in inbox["items"] if i["id"] == tid)
    assert item["origin"] == "https://birds.example.net" and item["admin_unread"] and item["files"] == 2
    assert tid in [i["id"] for i in c.get("/api/v1/admin/support", params={"origin": "self", "status": "open"}).json()["items"]]
    assert tid not in [i["id"] for i in c.get("/api/v1/admin/support", params={"origin": "hosted", "status": "open"}).json()["items"]]
    full = c.get(f"/api/v1/admin/support/{tid}").json()
    assert full["email"] == "zed@example.com" and full["app_version"] == "0.6.7.d"

    # admin replies (emails the person), they answer (reopens), admin closes
    n = len(mails)
    r = c.post(f"/api/v1/admin/support/{tid}/reply", data={"body": "Try restarting the Pi"})
    assert r.status_code == 201 and r.json()["messages"][-1]["author"] == "admin"
    assert mails[n][0] == ["zed@example.com"] and "replied" in mails[n][1]
    seen = c.get(f"/api/v1/support/threads/{tid}", params={"token": tok}).json()
    assert seen["messages"][-1]["author_name"] == "Chirp support"                        # the person sees the team, not a username
    c.patch(f"/api/v1/admin/support/{tid}", json={"status": "done"})
    r = c.post(f"/api/v1/support/threads/{tid}/messages", data={"token": tok, "body": "Still broken"})
    assert r.status_code == 201 and r.json()["status"] == "open"                        # answering reopens it

    stats = c.get("/api/v1/admin/support/stats").json()
    assert stats["support"]["problem"]["open"] >= 1 and "requests" in stats and stats["unread"] >= 1

    # deleted: hidden from the person and from "all"; purge removes files too
    assert c.delete(f"/api/v1/admin/support/{tid}").status_code == 204
    assert c.get(f"/api/v1/support/threads/{tid}", params={"token": tok}).status_code == 404
    assert tid in [i["id"] for i in c.get("/api/v1/admin/support", params={"status": "deleted"}).json()["items"]]
    assert tid not in [i["id"] for i in c.get("/api/v1/admin/support", params={"status": "all"}).json()["items"]]
    assert c.delete(f"/api/v1/admin/support/{tid}", params={"purge": 1}).status_code == 204
    assert c.get(f"/api/v1/admin/support/{tid}").status_code == 404
    assert not os.listdir(support._files_dir(tid))


def test_scrub_hides_secrets():
    from app.api.support import scrub
    out = scrub("key chirp-AbCdEfGhIjKlMnOp1234 Bearer eyJhbGciOi.x.y password=hunter2 rtsp://admin:pw@10.0.0.5/s ada@example.com 192.168.1.20")
    for bad in ("AbCdEfGhIjKlMnOp", "eyJhbGciOi", "hunter2", "admin:pw", "ada@example.com", "192.168.1.20"):
        assert bad not in out, bad
