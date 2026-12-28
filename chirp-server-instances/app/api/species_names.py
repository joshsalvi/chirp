"""GET /api/v1/species/languages and /api/v1/species/names?locale=de"""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..services import species_names as sn

router = APIRouter()


@router.get("/languages")
def languages():
    return [{"code": "", "name": "English"}] + [{"code": k, "name": v} for k, v in sn.LANGUAGES.items()]


@router.get("/names")
def names(locale: str, response: Response, db: Session = Depends(get_db)):
    from ..models import AppSettings
    if locale not in sn.LANGUAGES:
        raise HTTPException(400, "Unsupported language")
    s = db.query(AppSettings).first()
    try:
        out = sn.names(locale, getattr(s, "ebird_api_key", None))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Couldn't get bird names from eBird: {str(e)[:150]}")
    response.headers["Cache-Control"] = "private, max-age=604800"
    return {"locale": locale, "names": out}
