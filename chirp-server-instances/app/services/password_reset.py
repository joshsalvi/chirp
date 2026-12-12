"""
Password reset links, made by a global admin (Global Admin → Users).

A link carries a signed token: the account id, an expiry (24 hours) and a
fingerprint of the current password hash, so it stops working once used
(the hash changes) or once the person changes their password another way.
It's signed with a key derived from CHIRP_SECRET_KEY, not the key itself,
so a reset token can never pass as a sign-in token.
"""
import hashlib
import hmac
from datetime import datetime, timedelta
from typing import Optional

HOURS = 24
MIN_LENGTH = 6          # same rule as registration (api/auth.py)


def _key() -> bytes:
    from ..config import settings
    return hmac.new(settings.secret_key.encode(), b"chirp-password-reset-v1", hashlib.sha256).digest()


def _fingerprint(hashed_pw: str) -> str:
    return hashlib.sha256((hashed_pw or "").encode()).hexdigest()[:16]


def make_token(user) -> str:
    import jwt
    payload = {"uid": user.id, "fp": _fingerprint(user.hashed_pw), "purpose": "password-reset",
               "exp": datetime.utcnow() + timedelta(hours=HOURS)}
    return jwt.encode(payload, _key(), algorithm="HS256")


def check_token(reg, token: str):
    """The GlobalUser the token belongs to, or None (bad, expired or used)."""
    import jwt
    from ..registry_models import GlobalUser
    try:
        p = jwt.decode(token or "", _key(), algorithms=["HS256"])
    except Exception:
        return None
    if p.get("purpose") != "password-reset":
        return None
    u = reg.query(GlobalUser).filter(GlobalUser.id == p.get("uid")).first()
    if not u or not u.active or not hmac.compare_digest(p.get("fp", ""), _fingerprint(u.hashed_pw)):
        return None
    return u


def email(user, link: str, base: str) -> bool:
    """Emails the link; False when there's no address or no mail server."""
    from html import escape
    from .platform_mail import send_platform_email
    if not user.email or "@" not in user.email:
        return False
    subject = "Reset your Chirp password"
    html = (f"<p>Hi {escape(user.username)},</p>"
            f"<p>An administrator started a password reset for your Chirp account "
            f"<b>{escape(user.username)}</b>. Use the button below to choose a new password. "
            f"The link works for {HOURS} hours and only once.</p>"
            f"<p>If you didn't expect this, you can ignore it; your password stays the same.</p>")
    text = (f"Hi {user.username},\n\nAn administrator started a password reset for your Chirp account "
            f"{user.username}. Choose a new password here (works for {HOURS} hours, once):\n\n{link}\n\n"
            f"If you didn't expect this, ignore it; your password stays the same.\n")
    return send_platform_email(user.email, subject, subject, "Choose a new password", html, text,
                               cta_url=link, cta_label="Choose a new password", server_url=base)


def set_password(reg, user, password: str) -> None:
    """New password on the account and every location's copy of it."""
    from ..api.auth import _get_crypt, set_account_password
    hashed = _get_crypt().hash(password)
    user.hashed_pw = hashed
    reg.commit()
    set_account_password(user.username, hashed)
