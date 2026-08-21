from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas, stock_data, auth
from ..database import get_db

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("/daily")
def daily_feed(user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    """Today's swipe deck — top performers first, already-swiped symbols
    excluded so the deck only shows fresh cards."""
    quotes = stock_data.get_daily_quotes()
    swiped = {s.symbol for s in db.query(models.Swipe).filter(models.Swipe.user_id == user.id).all()}
    deck = [q for q in quotes if q["symbol"] not in swiped]
    return {"date": __import__("datetime").date.today().isoformat(), "count": len(deck), "stocks": deck}


@router.get("/leaderboard")
def leaderboard(user: models.User = Depends(auth.get_current_user)):
    """Full ranked list (top + bottom performers) for a market-overview view."""
    quotes = stock_data.get_daily_quotes()
    return {"top": quotes[:10], "bottom": quotes[-10:][::-1]}


@router.get("/{symbol}")
def stock_detail(symbol: str, user: models.User = Depends(auth.get_current_user)):
    quote = stock_data.get_quote(symbol.upper())
    history = stock_data.get_history(symbol.upper())
    return {"quote": quote, "history": history}


@router.post("/swipe")
def swipe(payload: schemas.SwipeRequest, user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    if payload.action not in ("LIKE", "SKIP"):
        raise HTTPException(status_code=400, detail="action must be LIKE or SKIP")
    existing = db.query(models.Swipe).filter(
        models.Swipe.user_id == user.id, models.Swipe.symbol == payload.symbol
    ).first()
    if existing:
        existing.action = payload.action
    else:
        db.add(models.Swipe(user_id=user.id, symbol=payload.symbol, action=payload.action))
    db.commit()
    return {"ok": True}


@router.get("/watchlist/mine")
def my_watchlist(user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    liked = db.query(models.Swipe).filter(models.Swipe.user_id == user.id, models.Swipe.action == "LIKE").all()
    symbols = [s.symbol for s in liked]
    quotes = [stock_data.get_quote(sym) for sym in symbols]
    return {"stocks": quotes}
