"""Support on a self-hosted server: everything relays to ourchirp.com, and only
what the person typed and attached (plus this server's address and version) is sent."""
import json


class Resp:
    def __init__(self, code, body, content=b"", ctype="application/json"):
        self.status_code, self._body, self.content = code, body, content
        self.headers = {"content-type": ctype, "content-disposition": "attachment; filename=x.log"}

    def json(self):
        return self._body


def test_relays_to_the_hub(client, monkeypatch):
    from app.api import support
    support._recent.clear()
    sent = []

    def fake(method, url, data=None, files=None, params=None, timeout=None, headers=None):
        sent.append({"method": method, "url": url, "data": data, "files": files, "params": params, "headers": headers})
        if url.endswith("/threads") and method == "POST":
            return Resp(201, {"ok": True, "id": "t1", "token": "tok", "status": "open"})
        if "/files/" in url:
            return Resp(200, None, b"LOG", "text/plain")
        if url.endswith("/messages"):
            return Resp(201, {"id": "t1", "status": "open", "messages": []})
        return Resp(200, {"id": "t1", "status": "open", "messages": [{"author": "admin", "body": "hi"}]})
    monkeypatch.setattr(support.httpx, "request", fake)

    r = client.post("/api/v1/support/threads", data={"kind": "question", "message": "How do I add a camera?"},
                    files=[("files", ("notes.txt", b"my notes", "text/plain"))])
    assert r.status_code == 201 and r.json()["token"] == "tok"
    s = sent[-1]
    assert s["url"] == "https://ourchirp.com/api/v1/support/threads" and s["method"] == "POST"
    assert s["data"]["message"] == "How do I add a camera?" and s["data"]["app_version"]
    assert set(s["data"]) <= {"kind", "message", "email", "name", "page", "origin", "app_version", "site_hint"}
    assert s["files"][0][1][0] == "notes.txt" and s["files"][0][1][1] == b"my notes"
    assert "email" not in json.dumps(s["headers"]).lower()                     # never in headers

    assert client.get("/api/v1/support/threads/t1", params={"token": "tok"}).json()["messages"][0]["author"] == "admin"
    assert sent[-1]["params"] == {"token": "tok"}
    assert client.post("/api/v1/support/threads/t1/messages", data={"token": "tok", "body": "thanks"}).status_code == 201
    assert client.get("/api/v1/support/threads/t1/files/abc", params={"token": "tok"}).content == b"LOG"

    def down(*a, **k):
        raise support.httpx.ConnectError("no route")
    monkeypatch.setattr(support.httpx, "request", down)
    r = client.get("/api/v1/support/threads/t1", params={"token": "tok"})
    assert r.status_code == 502 and "internet" in r.json()["detail"]


def test_diagnostics_are_scrubbed(client):
    from app.services import log_buffer
    import logging
    logging.getLogger("chirp.test").warning("upload failed key=chirp-AbCdEfGhIjKlMnOpQr from 192.168.1.9")
    text = client.get("/api/v1/support/diagnostics").json()["text"]
    assert text.startswith("Chirp ") and "Stations:" in text
    assert "AbCdEfGhIjKlMnOp" not in text and "192.168.1.9" not in text
