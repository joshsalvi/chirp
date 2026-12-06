"""
Share links: the signed-in API that makes and revokes them, and the
public page a link opens.

  POST   /api/v1/recordings/{id}/share   {"days": 30 | null}  → a new link (null or 0 = never expires)
  GET    /api/v1/recordings/{id}/shares                        → this recording's links
  GET    /api/v1/shares                                        → every link at the site (admins) or your own
  DELETE /api/v1/shares/{token}                                → revoke (whoever made it, or an admin)

  GET /s/{token}                  public page: photo, player, spectrogram, the birds heard
  GET /s/{token}/audio            the recording (?enhanced=1 for the clearer version)
  GET /s/{token}/spectrogram.png
  GET /s/{token}/strip.png        small spectrogram strip for the scrubber

The public routes need no account; each request checks the link is still
live (services/shares.py).
"""
import html
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Recording, ShareToken
from ..services import shares
from .auth import get_current_user, who_is

router = APIRouter()          # /api/v1
public_router = APIRouter()   # /s


class ShareIn(BaseModel):
    days: Optional[int] = None
    default: bool = False     # true: use the site's default expiry, ignoring `days`


def _settings(db):
    from ..models import AppSettings
    return db.query(AppSettings).first()


def _who(request: Request, user) -> tuple:
    return who_is(request, user)


def _title(db, rec) -> str:
    try:
        from .recordings import recording_to_out
        out = recording_to_out(rec, db)
        names = []
        for d in sorted(out.detections, key=lambda d: -d.confidence):
            if d.common_name not in names:
                names.append(d.common_name)
        return ", ".join(names[:3]) or (out.top_species or "A recording")
    except Exception:
        return rec.top_species or "A recording"


@router.post("/recordings/{recording_id}/share")
def create_share(recording_id: str, request: Request, body: Optional[ShareIn] = None,
                 db: Session = Depends(get_db), user=Depends(get_current_user)):
    rec = db.query(Recording).filter(Recording.id == recording_id).first()
    if not rec or rec.deleted_at:
        raise HTTPException(404, "Recording not found")
    if rec.archived_at:
        raise HTTPException(409, "This recording's sound was archived, so there's nothing to play on a shared page.")
    s = _settings(db)
    if s is not None and s.public_shares_enabled is False:
        raise HTTPException(403, "Sharing links is turned off for this site. An admin can turn it on in Settings.")
    default_days = shares.DEFAULT_DAYS if s is None or s.share_default_days is None else s.share_default_days
    body = body or ShareIn(default=True)
    days = default_days if body.default else body.days
    if days is not None and not 0 <= int(days) <= 1825:
        raise HTTPException(422, "Choose between 1 day and 5 years, or no expiry.")
    row = shares.create(db, rec.id, days or None, _who(request, user)[0])
    return shares.to_out(row, _title(db, rec))


@router.get("/recordings/{recording_id}/shares")
def list_recording_shares(recording_id: str, request: Request, db: Session = Depends(get_db),
                          user=Depends(get_current_user)):
    q = db.query(ShareToken).filter(ShareToken.recording_id == recording_id)
    name, admin = _who(request, user)
    if not admin:
        q = q.filter(ShareToken.created_by == name)
    rows = q.order_by(ShareToken.created_at.desc()).all()
    s = _settings(db)
    return {"shares": [shares.to_out(r) for r in rows if shares.is_live(r)],
            "enabled": s is None or s.public_shares_enabled is not False,
            "default_days": shares.DEFAULT_DAYS if s is None or s.share_default_days is None else s.share_default_days}


@router.get("/shares")
def list_shares(request: Request, include_expired: bool = False, db: Session = Depends(get_db),
                user=Depends(get_current_user)):
    q = db.query(ShareToken)
    name, admin = _who(request, user)
    if not admin:
        q = q.filter(ShareToken.created_by == name)
    rows = q.order_by(ShareToken.created_at.desc()).limit(500).all()
    recs = {r.id: r for r in db.query(Recording).filter(Recording.id.in_([x.recording_id for x in rows])).all()} if rows else {}
    out = []
    for r in rows:
        if not include_expired and not shares.is_live(r):
            continue
        rec = recs.get(r.recording_id)
        item = shares.to_out(r, rec.top_species if rec else None)
        item["recorded_at"] = rec.trigger_timestamp.isoformat() + "Z" if rec and rec.trigger_timestamp else None
        out.append(item)
    s = _settings(db)
    return {"shares": out,
            "enabled": s is None or s.public_shares_enabled is not False,
            "default_days": shares.DEFAULT_DAYS if s is None or s.share_default_days is None else s.share_default_days}


@router.delete("/shares/{token}")
def revoke_share(token: str, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    row = db.query(ShareToken).filter(ShareToken.token == token).first()
    if not row:
        raise HTTPException(404, "Link not found")
    name, admin = _who(request, user)
    if not admin and (name is None or row.created_by != name):
        raise HTTPException(403, "Only whoever shared it or an admin can stop this link.")
    db.delete(row)
    db.commit()
    return {"ok": True}


# ── Public page ───────────────────────────────────────────────────────────────

_GONE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Link expired · Chirp</title><link rel="icon" href="/favicon.svg">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0f1a12;color:#efe9da;font:16px/1.5 -apple-system,system-ui,sans-serif;text-align:center;padding:24px}
a{color:#f2c230}h1{font:600 26px Georgia,serif;margin:0 0 8px}</style></head>
<body><main><h1>This link has expired</h1><p>The recording isn't shared anymore. Ask whoever sent it for a new link.</p>
<p><a href="/about">What is Chirp?</a></p></main></body></html>"""


def _fmt_when(ts: Optional[datetime]) -> str:
    if not ts:
        return ""
    return ts.strftime("%B %-d, %Y")


def _page(token: str, db, share, rec, base: str) -> str:
    from .recordings import recording_to_out
    from .lite import display_photo
    out = recording_to_out(rec, db)
    birds, seen = [], set()
    for d in sorted(out.detections, key=lambda d: d.start_time):
        if d.common_name not in seen:
            seen.add(d.common_name)
            birds.append({"name": d.common_name, "sci": d.scientific_name or "", "at": round(d.start_time, 1),
                          "conf": round(d.confidence * 100)})
    top = max(out.detections, key=lambda d: d.confidence) if out.detections else None
    photo = display_photo(top.bird_photo_url) if top and top.bird_photo_url else ""
    title = ", ".join(b["name"] for b in sorted(birds, key=lambda b: -b["conf"])[:2]) or "A recording"
    when = _fmt_when(rec.trigger_timestamp)
    until = (f"This link works until {share.expires_at.strftime('%B %-d, %Y')}."
             if share.expires_at else "This link doesn't expire.")
    e = html.escape
    url = f"{base}/s/{token}"
    data = json.dumps({"duration": out.duration_seconds or 0, "birds": birds})
    photo_tag = (f'<img class="photo" src="{e(photo)}" alt="{e(top.common_name)}" referrerpolicy="no-referrer">'
                 if photo else "")
    rows = "".join(
        f'<li><button type="button" data-at="{b["at"]}"><span class="t">{int(b["at"] // 60)}:{int(b["at"] % 60):02d}</span>'
        f'<span class="n">{e(b["name"])}</span><span class="s">{e(b["sci"])}</span></button></li>' for b in birds)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<title>{e(title)} · heard {e(when)} · Chirp</title>
<meta name="description" content="{e(title)}, recorded {e(when)} with Chirp. Listen and see the call.">
<meta property="og:type" content="music.song"><meta property="og:site_name" content="Chirp">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="Heard {e(when)}. Tap to listen.">
<meta property="og:url" content="{e(url)}">{f'<meta property="og:image" content="{e(photo)}">' if photo else ''}
<meta property="og:audio" content="{e(url)}/audio"><meta name="twitter:card" content="{'summary_large_image' if photo else 'summary'}">
<link rel="icon" href="/favicon.svg"><meta name="theme-color" content="#0f1a12">
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#0f1a12;color:#efe9da;font:16px/1.5 -apple-system,BlinkMacSystemFont,"DM Sans",system-ui,sans-serif;-webkit-font-smoothing:antialiased}}
main{{max-width:720px;margin:0 auto;padding:max(20px,env(safe-area-inset-top)) 20px 40px}}
.photo{{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:20px;background:#1a2a1e}}
h1{{font:600 clamp(28px,7vw,40px)/1.1 Georgia,"Lora",serif;margin:20px 0 4px;letter-spacing:-.5px}}
.meta{{color:#a9b4a5;margin:0 0 18px}}
.player{{background:#16241a;border:1px solid #24382a;border-radius:18px;padding:14px}}
.row{{display:flex;align-items:center;gap:12px}}
.play{{flex:none;width:52px;height:52px;border-radius:50%;border:0;background:#f2c230;color:#15130a;cursor:pointer;display:grid;place-items:center}}
.play svg{{width:22px;height:22px}}
.track{{position:relative;flex:1;height:64px;border-radius:10px;overflow:hidden;background:#0b140d;cursor:pointer;touch-action:pan-y}}
.track img{{position:absolute;inset:0;width:100%;height:100%;object-fit:fill;opacity:.95}}
.played{{position:absolute;inset:0 auto 0 0;background:rgba(242,194,48,.18);pointer-events:none}}
.head{{position:absolute;top:0;bottom:0;width:2px;background:#f2c230;pointer-events:none}}
.clock{{display:flex;justify-content:space-between;color:#a9b4a5;font:12px ui-monospace,monospace;margin-top:6px}}
.opts{{display:flex;gap:16px;margin-top:10px;color:#a9b4a5;font-size:14px}}
.opts label{{display:flex;gap:6px;align-items:center;cursor:pointer}}
.spec{{display:block;width:100%;border-radius:12px;margin-top:14px;background:#0b140d}}
ul{{list-style:none;padding:0;margin:20px 0 0}}li button{{all:unset;box-sizing:border-box;width:100%;display:grid;grid-template-columns:52px 1fr;gap:2px 12px;padding:12px 4px;border-top:1px solid #22332a;cursor:pointer}}
li button:hover{{background:#16241a}}.t{{grid-row:span 2;color:#f2c230;font:13px ui-monospace,monospace;padding-top:3px}}.n{{font-weight:600}}.s{{color:#a9b4a5;font-style:italic;font-size:14px}}
footer{{margin-top:28px;color:#8d988a;font-size:14px;display:flex;flex-wrap:wrap;gap:8px 16px;justify-content:space-between}}
footer a{{color:#f2c230;text-decoration:none}}
</style></head><body><main>
{photo_tag}
<h1>{e(title)}</h1>
<p class="meta">Heard {e(when)} · {round(out.duration_seconds or 0)} s · recorded with Chirp</p>
<section class="player" aria-label="Recording">
  <div class="row">
    <button class="play" id="play" type="button" aria-label="Play"><svg viewBox="0 0 24 24" fill="currentColor"><path id="icon" d="M8 5v14l11-7z"/></svg></button>
    <div class="track" id="track" role="slider" tabindex="0" aria-label="Position" aria-valuemin="0" aria-valuemax="{round(out.duration_seconds or 0)}" aria-valuenow="0">
      <img src="/s/{e(token)}/strip.png" alt="" draggable="false"><div class="played" id="played"></div><div class="head" id="head" style="left:0"></div>
    </div>
  </div>
  <div class="clock"><span id="now">0:00</span><span id="len"></span></div>
  <div class="opts"><label><input type="checkbox" id="clear"> Clearer sound</label></div>
  <audio id="a" preload="metadata" src="/s/{e(token)}/audio"></audio>
</section>
<img class="spec" src="/s/{e(token)}/spectrogram.png" alt="Spectrogram of the recording, with each bird marked where it sings" loading="lazy">
{f'<ul aria-label="Birds in this recording">{rows}</ul>' if rows else ''}
<footer><span>{e(until)}</span><a href="/about">Chirp: know every bird in your yard →</a></footer>
</main>
<script>
const D={data};const a=document.getElementById('a'),tr=document.getElementById('track'),pl=document.getElementById('played'),hd=document.getElementById('head'),ic=document.getElementById('icon');
const fmt=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0');
const len=()=>isFinite(a.duration)&&a.duration>0?a.duration:D.duration;document.getElementById('len').textContent=fmt(D.duration);
function draw(){{const f=Math.min(1,a.currentTime/len()||0);pl.style.width=(f*100)+'%';hd.style.left=(f*100)+'%';document.getElementById('now').textContent=fmt(a.currentTime);tr.setAttribute('aria-valuenow',Math.round(a.currentTime));}}
a.addEventListener('timeupdate',draw);a.addEventListener('play',()=>{{ic.setAttribute('d','M7 5h4v14H7zM13 5h4v14h-4z');loop();}});a.addEventListener('pause',()=>ic.setAttribute('d','M8 5v14l11-7z'));a.addEventListener('ended',()=>ic.setAttribute('d','M8 5v14l11-7z'));
function loop(){{draw();if(!a.paused)requestAnimationFrame(loop);}}
document.getElementById('play').onclick=()=>a.paused?a.play():a.pause();
function seek(t){{a.currentTime=Math.max(0,Math.min(len()-0.05,t));draw();}}
tr.addEventListener('pointerdown',e=>{{tr.setPointerCapture(e.pointerId);const at=ev=>{{const r=tr.getBoundingClientRect();seek((ev.clientX-r.left)/r.width*len());}};at(e);
 const mv=ev=>at(ev),up=()=>{{tr.removeEventListener('pointermove',mv);tr.removeEventListener('pointerup',up);tr.removeEventListener('pointercancel',up);}};
 tr.addEventListener('pointermove',mv);tr.addEventListener('pointerup',up);tr.addEventListener('pointercancel',up);}});
tr.addEventListener('keydown',e=>{{if(e.key==='ArrowRight')seek(a.currentTime+2);if(e.key==='ArrowLeft')seek(a.currentTime-2);if(e.key===' '){{e.preventDefault();a.paused?a.play():a.pause();}}}});
document.querySelectorAll('[data-at]').forEach(b=>b.onclick=()=>{{seek(+b.dataset.at);a.play();}});
document.getElementById('clear').onchange=e=>{{const t=a.currentTime,p=!a.paused;a.src='/s/{e(token)}/audio'+(e.target.checked?'?enhanced=1':'');a.addEventListener('loadedmetadata',()=>{{a.currentTime=t;if(p)a.play();}},{{once:true}});}};
</script></body></html>"""


def _base(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}"


_NOINDEX = {"X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}


@public_router.get("/s/{token}", response_class=HTMLResponse)
def public_page(token: str, request: Request):
    with shares.open_share(token) as (db, share, rec):
        if not share:
            return HTMLResponse(_GONE, status_code=410, headers=_NOINDEX)
        page = _page(token, db, share, rec, _base(request))
        share.view_count = (share.view_count or 0) + 1
        share.last_viewed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.commit()
        return HTMLResponse(page, headers={**_NOINDEX, "Cache-Control": "no-store"})


@public_router.get("/s/{token}/audio")
def public_audio(token: str, enhanced: bool = False):
    from .recordings import stream_audio, stream_audio_enhanced
    with shares.open_share(token) as (db, share, rec):
        if not share:
            raise HTTPException(410, "This link has expired")
        resp = stream_audio_enhanced(rec.id, db) if enhanced else stream_audio(rec.id, db)
        resp.headers.update({**_NOINDEX, "Cache-Control": "private, max-age=3600"})
        return resp


@public_router.get("/s/{token}/spectrogram.png")
def public_spectrogram(token: str):
    from .recordings import get_spectrogram
    with shares.open_share(token) as (db, share, rec):
        if not share:
            raise HTTPException(410, "This link has expired")
        resp = get_spectrogram(rec.id, thumb=False, scale="auto", db=db)
        resp.headers.update({**_NOINDEX, "Cache-Control": "private, max-age=3600"})
        return resp


@public_router.get("/s/{token}/strip.png")
def public_strip(token: str):
    from .lite import strip
    with shares.open_share(token) as (db, share, rec):
        if not share:
            raise HTTPException(410, "This link has expired")
        resp = strip(rec.id, db=db)
        resp.headers.update({**_NOINDEX, "Cache-Control": "private, max-age=3600"})
        return resp
