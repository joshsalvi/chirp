"""Global Admin → Users: password reset links and deleting accounts."""
import uuid

import pytest


@pytest.fixture
def setup():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker
    from app.api import admin_panel, auth
    from app.api.auth import _get_crypt
    from app.instance_registry import get_engine_for_instance, provision_instance_database
    from app.models import AppSettings, Comment, InboxNotification, User
    from app.registry_db import RegistrySessionLocal, init_registry_db
    from app.registry_models import GlobalUser, Instance, Membership

    init_registry_db()
    tag = uuid.uuid4().hex[:8]
    fname = f"users-{tag}.db"
    provision_instance_database(fname)
    reg = RegistrySessionLocal()
    boss = GlobalUser(id=f"boss-{tag}", username=f"boss{tag}", hashed_pw="x", is_global_admin=True)
    ann = GlobalUser(id=f"ann-{tag}", username=f"ann{tag}", email="ann@example.org",
                     hashed_pw=_get_crypt().hash("old-password"))
    inst = Instance(id=f"inst-{tag}", name=f"Garden {tag}", db_filename=fname, invite_code=f"G{tag}",
                    created_by_user_id=ann.id)
    reg.add_all([boss, ann, inst]); reg.flush()
    reg.add(Membership(id=f"m-{tag}", user_id=ann.id, instance_id=inst.id, role="admin"))
    reg.commit(); reg.close()
    db = sessionmaker(bind=get_engine_for_instance(fname))()
    if not db.query(AppSettings).first():
        db.add(AppSettings(id=1))
    local = User(id=f"lu-{tag}", username=f"ann{tag}", hashed_pw="x", role="admin", active=True)
    db.add(local); db.flush()
    db.add(InboxNotification(user_id=local.id, title="New bird"))
    db.add(Comment(author=f"ann{tag}", body="a note"))
    db.commit(); db.close()

    app = FastAPI()
    app.include_router(admin_panel.router, prefix="/api/v1/admin")
    app.include_router(auth.router, prefix="/api/v1/auth")
    me = GlobalUser(id=f"boss-{tag}", username=f"boss{tag}", hashed_pw="x", is_global_admin=True)
    app.dependency_overrides[admin_panel.get_current_global_admin] = lambda: me
    return TestClient(app), tag, fname


def test_reset_link_works_once_and_is_not_a_sign_in(setup, monkeypatch):
    c, tag, fname = setup
    from app.services import password_reset
    sent = {}
    monkeypatch.setattr(password_reset, "email", lambda u, link, base: sent.setdefault("link", link) and False)
    r = c.post(f"/api/v1/admin/users/ann-{tag}/reset-password", json={"send_email": True})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["email_sent"] is False and d["link"] and "/reset-password?token=" in d["link"]
    token = d["link"].split("token=")[1]
    from app.api.auth import verify_token
    assert verify_token(token) is None                       # different key: never a sign-in token
    assert c.get(f"/api/v1/auth/reset-password?token={token}").json()["username"] == f"ann{tag}"
    assert c.post("/api/v1/auth/reset-password", json={"token": token, "password": "abc"}).status_code == 400
    assert c.post("/api/v1/auth/reset-password", json={"token": token, "password": "brand-new-pw"}).status_code == 200
    assert c.post("/api/v1/auth/reset-password", json={"token": token, "password": "again-new-pw"}).status_code == 410
    assert c.get(f"/api/v1/auth/reset-password?token={token}").status_code == 410
    from app.api.auth import _get_crypt
    from app.registry_db import RegistrySessionLocal
    from app.registry_models import GlobalUser
    reg = RegistrySessionLocal()
    assert _get_crypt().verify("brand-new-pw", reg.query(GlobalUser).get(f"ann-{tag}").hashed_pw)
    reg.close()
    assert c.get("/api/v1/auth/reset-password?token=junk").status_code == 410


def test_reset_emails_when_it_can(setup, monkeypatch):
    c, tag, _ = setup
    from app.services import password_reset
    monkeypatch.setattr(password_reset, "email", lambda u, link, base: True)
    d = c.post(f"/api/v1/admin/users/ann-{tag}/reset-password").json()
    assert d["email_sent"] is True and d["link"] is None and d["email"] == "ann@example.org"


def test_delete_checks_and_cleans_up(setup):
    c, tag, fname = setup
    chk = c.get(f"/api/v1/admin/users/ann-{tag}/delete-check").json()
    assert chk["blocked"] is None and chk["locations"][0]["only_admin"] is True
    assert c.get(f"/api/v1/admin/users/boss-{tag}/delete-check").json()["blocked"]      # yourself
    assert c.delete(f"/api/v1/admin/users/boss-{tag}").status_code == 400
    r = c.delete(f"/api/v1/admin/users/ann-{tag}")
    assert r.status_code == 200 and r.json()["local_rows"] == 1
    from sqlalchemy.orm import sessionmaker
    from app.instance_registry import get_engine_for_instance
    from app.models import Comment, InboxNotification, User
    from app.registry_db import RegistrySessionLocal
    from app.registry_models import GlobalUser, Instance, Membership
    reg = RegistrySessionLocal()
    assert reg.query(GlobalUser).get(f"ann-{tag}") is None
    assert reg.query(Membership).filter(Membership.user_id == f"ann-{tag}").count() == 0
    inst = reg.query(Instance).get(f"inst-{tag}")
    assert inst is not None and inst.created_by_user_id is None         # location stays
    reg.close()
    db = sessionmaker(bind=get_engine_for_instance(fname))()
    assert db.query(User).filter(User.username == f"ann{tag}").count() == 0
    assert db.query(InboxNotification).filter(InboxNotification.user_id == f"lu-{tag}").count() == 0
    assert db.query(Comment).filter(Comment.author == f"ann{tag}").count() == 0
    db.close()


def test_demo_account_protected(setup):
    c, tag, _ = setup
    from app.registry_db import RegistrySessionLocal
    from app.registry_models import GlobalUser
    from app.services.demo import DEMO_USER
    reg = RegistrySessionLocal()
    demo = reg.query(GlobalUser).filter(GlobalUser.username == DEMO_USER).first()
    if not demo:
        demo = GlobalUser(id=f"demo-{tag}", username=DEMO_USER, hashed_pw="x"); reg.add(demo); reg.commit()
    did = demo.id
    reg.close()
    assert c.delete(f"/api/v1/admin/users/{did}").status_code == 400
    assert c.post(f"/api/v1/admin/users/{did}/reset-password").status_code == 400
