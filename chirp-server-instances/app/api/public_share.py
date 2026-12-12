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
  GET /s/{token}/waveform         waveform points for the player (as on the recording page)

The public routes need no account; each request checks the link is still
live (services/shares.py).
"""
import html
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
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


def rank_species(dets) -> list:
    """Species names, most certain first: best confidence, then how many
    times it was detected (the recording page orders its cards the same way)."""
    best, count = {}, {}
    for d in dets:
        best[d.common_name] = max(best.get(d.common_name, 0), d.confidence or 0)
        count[d.common_name] = count.get(d.common_name, 0) + 1
    return sorted(best, key=lambda n: (-best[n], -count[n]))


def public_photos(db, name: str, fallback: str = None) -> list:
    """The bird's photos as on its profile page (main one, then up to five
    from iNaturalist/Wikipedia), web addresses only: a photo stored on this
    server needs a signed-in request, which a public page can't make."""
    from ..models import BirdProfile
    from .lite import display_photo
    p = db.query(BirdProfile).filter(BirdProfile.common_name == name).first()
    out, seen = [], set()
    if p:
        cands = [{"url": p.photo_url, "credit": p.photo_credit}] + [
            {"url": x.get("url"), "credit": x.get("credit")} for x in (p.extra_photos or [])[:5]]
    else:
        cands = []
    if fallback:
        cands.append({"url": fallback, "credit": None})
    for c in cands:
        u = c.get("url") or ""
        if u.startswith(("https://", "http://")) and u not in seen:
            seen.add(u)
            out.append({"url": display_photo(u), "credit": c.get("credit")})
    return out[:6]


def _page(token: str, db, share, rec, base: str) -> str:
    from .recordings import recording_to_out
    from .lite import display_photo
    out = recording_to_out(rec, db)
    from ..services.audio_processor import pick_species_colors
    dets = sorted(out.detections, key=lambda d: d.start_time or 0)
    # Same colours as the spectrogram's boxes and the recording page's
    # waveform: the site's palette over species in order of first call.
    palette = getattr(_settings(db), "detection_color_palette", None) or "vivid"
    colors = pick_species_colors(list(dict.fromkeys(d.common_name for d in dets)), palette)
    birds, seen = [], set()
    for d in dets:
        if d.common_name not in seen:
            seen.add(d.common_name)
            birds.append({"name": d.common_name, "sci": d.scientific_name or "", "at": round(d.start_time, 1),
                          "conf": round(d.confidence * 100), "color": colors.get(d.common_name, "#ef4444")})
    # One link per identification: a bird's overlapping (or touching)
    # detection windows join into one longer link, start to stop. BirdNET's
    # 5 s windows step every 2.5 s, so a bird that keeps calling is one link.
    groups, open_ = [], {}
    for d in dets:
        st, en = float(d.start_time or 0), float(d.end_time or d.start_time or 0)
        g = open_.get(d.common_name)
        if g is not None and st <= g["end"] + 0.01:
            g["end"] = max(g["end"], en)
            g["conf"] = max(g["conf"], round(d.confidence * 100))
        else:
            g = {"start": st, "end": en, "name": d.common_name, "sci": d.scientific_name or "",
                 "conf": round(d.confidence * 100), "color": colors.get(d.common_name, "#ef4444")}
            open_[d.common_name] = g
            groups.append(g)
    groups.sort(key=lambda g: (g["start"], -g["conf"]))
    regions = [{"s": d.start_time or 0, "e": d.end_time or 0, "c": colors.get(d.common_name, "#ef4444"),
                "t": f"{d.common_name} {round(d.confidence * 100)}%"} for d in dets]
    ranked = rank_species(dets)
    top = max(out.detections, key=lambda d: d.confidence) if out.detections else None
    photos = public_photos(db, top.common_name, top.bird_photo_url) if top else []
    photo = photos[0]["url"] if photos else ""
    title = ", ".join(ranked[:2]) or "A recording"
    when = _fmt_when(rec.trigger_timestamp)
    until = (f"This link works until {share.expires_at.strftime('%B %-d, %Y')}."
             if share.expires_at else "This link doesn't expire.")
    e = html.escape
    url = f"{base}/s/{token}"
    data = json.dumps({"duration": out.duration_seconds or 0, "regions": regions}).replace("</", "<\\/")
    def cap(p) -> str:
        return f'<figcaption>{e(p["credit"])}</figcaption>' if p.get("credit") else ""
    slides = "".join(
        f'<figure class="sl"><img class="photo" src="{e(p["url"])}" alt="{e(top.common_name) if not i else ""}" '
        f'referrerpolicy="no-referrer"{"" if i == 0 else " loading=lazy"}>'
        f'{cap(p)}</figure>'
        for i, p in enumerate(photos))
    on = ' class="on"'
    dots = "".join("<i" + (on if not i else "") + "></i>" for i in range(len(photos))) if len(photos) > 1 else ""
    dots_div = '<div class="dots" id="dots">' + dots + "</div>" if dots else ""
    photo_tag = (f'<div class="car" aria-roledescription="carousel" aria-label="Photos of {e(top.common_name)}">'
                 f'<div class="trk" id="trk">{slides}</div>{dots_div}</div>'
                 if photos else "")
    def mmss(t: float) -> str:
        return f"{int(t // 60)}:{t % 60:04.1f}"
    def row(g) -> str:
        return (f'<li><button type="button" data-at="{g["start"]:.2f}" data-to="{g["end"]:.2f}" style="--c:{e(g["color"])}">'
                f'<span class="t">{mmss(g["start"])}<br>–{mmss(g["end"])}</span>'
                f'<span class="ids"><span class="n">{e(g["name"])}<span class="cf">{g["conf"]}%</span></span>'
                f'<span class="s">{e(g["sci"])}</span></span></button></li>')
    rows = "".join(row(g) for g in groups)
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
.car{{position:relative}}.trk{{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;border-radius:20px;scrollbar-width:none;-webkit-overflow-scrolling:touch}}.trk::-webkit-scrollbar{{display:none}}
.sl{{flex:0 0 100%;scroll-snap-align:start;margin:0;position:relative}}
.photo{{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;background:#1a2a1e}}
.sl figcaption{{position:absolute;right:8px;bottom:8px;max-width:70%;font-size:11px;color:rgba(255,255,255,.75);background:rgba(0,0,0,.45);padding:2px 7px;border-radius:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.dots{{position:absolute;left:0;right:0;bottom:10px;display:flex;justify-content:center;gap:6px;pointer-events:none}}.dots i{{width:6px;height:6px;border-radius:50%;background:rgba(255,255,255,.45)}}.dots i.on{{background:#fff}}
h1{{font:600 clamp(28px,7vw,40px)/1.1 Georgia,"Lora",serif;margin:20px 0 4px;letter-spacing:-.5px}}
.meta{{color:#a9b4a5;margin:0 0 18px}}
.player{{background:#16241a;border:1px solid #24382a;border-radius:18px;overflow:hidden}}
.wave{{position:relative;height:56px;background:#0b140d;cursor:pointer;touch-action:pan-y;user-select:none;-webkit-user-select:none}}
.wave .lbl{{position:absolute;top:4px;left:8px;z-index:2;font-size:12px;font-weight:500;color:#9ca3af;pointer-events:none}}
.wave .rg{{position:absolute;top:0;bottom:0;opacity:.25;pointer-events:none}}
.bars{{position:absolute;inset:0;display:flex;align-items:center;gap:1px;padding:0 4px;pointer-events:none}}
.bars i{{flex:1;display:block;border-radius:1px;background:linear-gradient(#4b5563 50%,rgba(55,65,81,.7) 50%)}}
.bars i.p{{background:linear-gradient(#ef4444 50%,rgba(239,68,68,.7) 50%)}}
.wave .ph{{position:absolute;top:0;bottom:0;width:1px;background:rgba(255,255,255,.8);pointer-events:none}}
.wave .tm{{position:absolute;bottom:4px;right:8px;font:12px ui-monospace,monospace;color:#9ca3af;background:rgba(11,20,13,.6);padding:0 4px;border-radius:4px;pointer-events:none}}
.scrub{{position:relative;height:20px;cursor:pointer;touch-action:pan-y;user-select:none;-webkit-user-select:none;outline:none}}
.scrub .tr{{position:absolute;left:0;right:0;top:50%;height:4px;margin-top:-2px;border-radius:4px;background:#2f4234}}
.scrub .fl{{position:absolute;left:0;top:50%;height:4px;margin-top:-2px;border-radius:4px;background:#eab308}}
.scrub .th{{position:absolute;top:50%;width:16px;height:16px;border-radius:50%;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.5);transform:translate(-50%,-50%);pointer-events:none}}
.scrub:focus-visible .th{{outline:2px solid #eab308;outline-offset:2px}}
.ctl{{display:flex;align-items:center;gap:12px;padding:4px 16px 12px}}
.play{{flex:none;width:36px;height:36px;border-radius:50%;border:0;background:#ca8a04;color:#fff;cursor:pointer;display:grid;place-items:center}}
.play:hover{{background:#eab308}}.play svg{{width:16px;height:16px}}
.clock{{color:#9ca3af;font:12px ui-monospace,monospace}}
.opts{{margin-left:auto;color:#a9b4a5;font-size:13px}}
.opts label{{display:flex;gap:6px;align-items:center;cursor:pointer}}
.specbox{{all:unset;display:block;position:relative;width:100%;margin-top:14px;cursor:zoom-in}}
.spec{{display:block;width:100%;border-radius:12px;background:#0b140d}}
.exp{{position:absolute;right:8px;bottom:8px;display:flex;gap:4px;align-items:center;background:rgba(0,0,0,.6);color:rgba(255,255,255,.7);font-size:12px;padding:3px 8px;border-radius:6px}}
.big{{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.94);display:flex;align-items:center}}.big[hidden]{{display:none}}
.big .scroll{{width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch;padding:0 16px}}
.big img{{display:block;height:min(86vh,440px);width:auto;max-width:none;border-radius:12px}}
.big .x{{position:absolute;top:calc(env(safe-area-inset-top,0px) + 14px);right:14px;width:36px;height:36px;border-radius:50%;border:0;background:rgba(255,255,255,.12);color:#fff;font-size:22px;cursor:pointer;z-index:2}}
ul{{list-style:none;padding:0;margin:0}}li button{{all:unset;box-sizing:border-box;width:100%;display:grid;grid-template-columns:64px 1fr;gap:2px 12px;padding:12px 8px;border-top:1px solid #22332a;cursor:pointer;border-left:3px solid var(--c,#f2c230)}}
li button.on{{background:#1c2e21}}li button:focus-visible{{outline:2px solid #eab308;outline-offset:-2px}}
.ids{{display:grid;gap:1px 0}}.cf{{margin-left:auto;color:#a9b4a5;font:12px ui-monospace,monospace}}
li button:hover{{background:#16241a}}.t{{color:var(--c,#f2c230);line-height:1.35;font:13px ui-monospace,monospace;padding-top:3px}}.n{{font-weight:600;display:flex;align-items:center;gap:8px}}.n:before{{content:"";width:10px;height:10px;border-radius:3px;background:var(--c,#f2c230);flex:none}}.s{{color:#a9b4a5;font-style:italic;font-size:14px}}
.h2{{font-size:13px;font-weight:600;color:#a9b4a5;text-transform:uppercase;letter-spacing:.06em;margin:24px 0 6px}}
footer{{margin-top:28px;color:#8d988a;font-size:14px;display:flex;flex-wrap:wrap;gap:8px 16px;justify-content:space-between}}
footer a{{color:#f2c230;text-decoration:none}}
</style></head><body><main>
{photo_tag}
<h1>{e(title)}</h1>
<p class="meta">Heard {e(when)} · {round(out.duration_seconds or 0)} s · recorded with Chirp</p>
<section class="player" aria-label="Recording">
  <div class="wave" id="wave"><span class="lbl" id="lbl">Full Recording</span><div id="rgs"></div><div class="bars" id="bars"></div><div class="ph" id="ph" style="left:0"></div><div class="tm" id="tm">0:00 / 0:00</div></div>
  <div class="scrub" id="scrub" role="slider" tabindex="0" aria-label="Position" aria-valuemin="0" aria-valuemax="{round(out.duration_seconds or 0)}" aria-valuenow="0">
    <div class="tr"></div><div class="fl" id="fl" style="width:0"></div><div class="th" id="th" style="left:0"></div>
  </div>
  <div class="ctl">
    <button class="play" id="play" type="button" aria-label="Play"><svg viewBox="0 0 24 24" fill="currentColor"><path id="icon" d="M8 5v14l11-7z"/></svg></button>
    <span class="clock" id="clock">0:00 / 0:00</span>
    <span class="opts"><label><input type="checkbox" id="clear"> Enhanced</label></span>
  </div>
  <audio id="a" preload="metadata" src="/s/{e(token)}/audio"></audio>
</section>
<button type="button" class="specbox" id="specbtn" aria-label="Expand the spectrogram"><img class="spec" src="/s/{e(token)}/spectrogram.png" alt="Spectrogram of the recording, with each bird marked where it sings" loading="lazy"><span class="exp"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>Expand</span></button>
<div class="big" id="big" role="dialog" aria-label="Spectrogram, scroll sideways" hidden><button type="button" class="x" id="bigx" aria-label="Close">×</button><div class="scroll"><img src="/s/{e(token)}/spectrogram.png" alt="Spectrogram of the recording, expanded"></div></div>
{f'<h2 class="h2">{len(groups)} identification{"s" if len(groups) != 1 else ""} · tap one to hear it</h2><ul aria-label="Detections">{rows}</ul>' if rows else ''}
<footer><span>{e(until)}</span><a href="/about">Chirp: know every bird in your yard →</a></footer>
</main>
<script>
const D={data},N=200,H=26;let stopAt=null,onBtn=null,last=-1,el=[];const $=id=>document.getElementById(id);const a=$('a'),wave=$('wave'),scrub=$('scrub'),bars=$('bars'),ic=$('icon');
const fmt=s=>!s||isNaN(s)?'0:00':Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0');
const len=()=>isFinite(a.duration)&&a.duration>0?a.duration:D.duration;
const T=D.duration||1;$('rgs').innerHTML=D.regions.map(r=>`<div class="rg" title="${{r.t.replace(/"/g,'&quot;')}}" style="left:${{r.s/T*100}}%;width:${{Math.max(.3,(r.e-r.s)/T*100)}}%;background:${{r.c}};border-left:2px solid ${{r.c}}"></div>`).join('');
function setBars(h){{bars.innerHTML=h.map(v=>`<i style="height:${{Math.max(2,v)*2}}px"></i>`).join('');el=[...bars.children];last=-1;draw();}}
setBars(Array.from({{length:N}},(_,i)=>4+Math.abs(Math.sin(i*.18)*10+Math.sin(i*.07)*6)));
fetch('/s/{e(token)}/waveform').then(r=>r.ok?r.json():null).then(d=>{{if(!d||!Array.isArray(d.waveform))return;const raw=d.waveform.map(([m,x])=>Math.abs(x-m)),pk=Math.max(...raw,.001);setBars(raw.map(v=>Math.max(2,Math.round(v/pk*H))));}}).catch(()=>{{}});
function draw(){{if(stopAt!=null&&a.currentTime>=stopAt){{a.pause();stopAt=null;}}const d=len(),t=a.currentTime,f=d>0?Math.min(1,t/d):0,p=(f*100)+'%';$('ph').style.left=p;$('fl').style.width=p;$('th').style.left=p;
 const k=Math.ceil(f*el.length);if(k!==last){{el.forEach((b,i)=>b.classList.toggle('p',i<k));last=k;}}
 const c=fmt(t)+' / '+fmt(d);$('tm').textContent=c;$('clock').textContent=c;scrub.setAttribute('aria-valuenow',Math.round(t));}}
a.addEventListener('timeupdate',draw);a.addEventListener('loadedmetadata',draw);
a.addEventListener('play',()=>{{ic.setAttribute('d','M7 5h4v14H7zM13 5h4v14h-4z');loop();}});const stopI=()=>ic.setAttribute('d','M8 5v14l11-7z');a.addEventListener('pause',stopI);a.addEventListener('ended',stopI);
function loop(){{draw();if(!a.paused)requestAnimationFrame(loop);}}
$('play').onclick=()=>a.paused?a.play():a.pause();
function seek(t){{try{{a.currentTime=Math.max(0,Math.min(len()-0.05,t));}}catch(_){{}}draw();if(a.paused)a.play().catch(()=>{{}});}}
function drag(node){{node.addEventListener('pointerdown',e=>{{if(e.button>0)return;node.setPointerCapture(e.pointerId);const at=ev=>{{const r=node.getBoundingClientRect();seek(Math.max(0,Math.min(1,(ev.clientX-r.left)/r.width))*len());}};at(e);
 const mv=ev=>at(ev),up=()=>{{node.removeEventListener('pointermove',mv);node.removeEventListener('pointerup',up);node.removeEventListener('pointercancel',up);}};
 node.addEventListener('pointermove',mv);node.addEventListener('pointerup',up);node.addEventListener('pointercancel',up);}});}}
drag(wave);drag(scrub);
scrub.addEventListener('keydown',e=>{{if(e.key==='ArrowRight'){{e.preventDefault();seek(a.currentTime+2);}}if(e.key==='ArrowLeft'){{e.preventDefault();seek(a.currentTime-2);}}if(e.key===' '){{e.preventDefault();a.paused?a.play():a.pause();}}}});
// A detection link plays its span and stops at its end.
const rows=[...document.querySelectorAll('[data-at]')];
rows.forEach(b=>b.onclick=()=>{{stopAt=+b.dataset.to;onBtn&&onBtn.classList.remove('on');onBtn=b;b.classList.add('on');seek(+b.dataset.at);}});
a.addEventListener('timeupdate',()=>{{if(stopAt!=null&&a.currentTime>=stopAt){{a.pause();stopAt=null;}}}});
const clearSpan=()=>{{stopAt=null;onBtn&&onBtn.classList.remove('on');onBtn=null;}};wave.addEventListener('pointerdown',clearSpan);scrub.addEventListener('pointerdown',clearSpan);
const trk=$('trk'),dts=$('dots');if(trk&&dts)trk.addEventListener('scroll',()=>{{const k=Math.round(trk.scrollLeft/Math.max(trk.clientWidth,1));[...dts.children].forEach((d,i)=>d.classList.toggle('on',i===k));}},{{passive:true}});
const big=$('big');$('specbtn').onclick=()=>{{big.hidden=false;}};$('bigx').onclick=()=>{{big.hidden=true;}};big.addEventListener('click',e=>{{if(e.target===big)big.hidden=true;}});addEventListener('keydown',e=>{{if(e.key==='Escape')big.hidden=true;}});
$('clear').onchange=e=>{{const t=a.currentTime,p=!a.paused;$('lbl').textContent='Full Recording'+(e.target.checked?' (Enhanced)':'');a.src='/s/{e(token)}/audio'+(e.target.checked?'?enhanced=1':'');a.addEventListener('loadedmetadata',()=>{{a.currentTime=t;if(p)a.play();}},{{once:true}});}};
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


@public_router.get("/s/{token}/waveform")
def public_waveform(token: str):
    """The recording page's waveform data (200 points), for the shared page."""
    from fastapi import Response
    from .recordings import get_waveform
    with shares.open_share(token) as (db, share, rec):
        if not share:
            raise HTTPException(410, "This link has expired")
        data = get_waveform(rec.id, Response(), points=200, db=db)
    return JSONResponse(data, headers={**_NOINDEX, "Cache-Control": "private, max-age=3600"})
