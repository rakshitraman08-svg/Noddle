from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas, stock_data, auth
from ..database import get_db

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])
orders_router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.get("")
def get_portfolio(user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    holdings = db.query(models.Holding).filter(models.Holding.user_id == user.id, models.Holding.quantity > 0).all()
    rows = []
    total_invested = 0.0
    total_current = 0.0
    for h in holdings:
        quote = stock_data.get_quote(h.symbol)
        ltp = quote["ltp"]
        invested = h.avg_price * h.quantity
        current = ltp * h.quantity
        pnl = current - invested
        pnl_pct = (pnl / invested * 100) if invested else 0
        total_invested += invested
        total_current += current
        rows.append({
            "symbol": h.symbol,
            "segment": h.segment,
            "quantity": h.quantity,
            "avg_price": round(h.avg_price, 2),
            "ltp": ltp,
            "pct_change_today": quote["pct_change"],
            "invested": round(invested, 2),
            "current_value": round(current, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": round(pnl_pct, 2),
        })
    overall_pnl = total_current - total_invested
    overall_pnl_pct = (overall_pnl / total_invested * 100) if total_invested else 0
    return {
        "holdings": rows,
        "summary": {
            "invested": round(total_invested, 2),
            "current_value": round(total_current, 2),
            "pnl": round(overall_pnl, 2),
            "pnl_pct": round(overall_pnl_pct, 2),
            "wallet_balance": round(user.wallet_balance, 2),
        },
    }


@orders_router.post("")
def place_order(payload: schemas.OrderRequest, user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    if payload.side not in ("BUY", "SELL"):
        raise HTTPException(status_code=400, detail="side must be BUY or SELL")
    if payload.quantity <= 0:
        raise HTTPException(status_code=400, detail="quantity must be positive")
    if user.kyc_status != "verified":
        raise HTTPException(status_code=403, detail="Complete KYC before placing orders")

    quote = stock_data.get_quote(payload.symbol.upper())
    price = payload.price or quote["ltp"]
    cost = price * payload.quantity

    holding = db.query(models.Holding).filter(
        models.Holding.user_id == user.id, models.Holding.symbol == payload.symbol.upper(),
        models.Holding.segment == payload.segment,
    ).first()

    if payload.side == "BUY":
        if cost > user.wallet_balance:
            raise HTTPException(status_code=400, detail="Insufficient funds")
        user.wallet_balance -= cost
        if holding:
            new_qty = holding.quantity + payload.quantity
            holding.avg_price = ((holding.avg_price * holding.quantity) + cost) / new_qty
            holding.quantity = new_qty
        else:
            holding = models.Holding(
                user_id=user.id, symbol=payload.symbol.upper(), segment=payload.segment,
                quantity=payload.quantity, avg_price=price,
            )
            db.add(holding)
    else:  # SELL
        if not holding or holding.quantity < payload.quantity:
            raise HTTPException(status_code=400, detail="Insufficient holdings to sell")
        holding.quantity -= payload.quantity
        user.wallet_balance += cost

    order = models.Order(
        user_id=user.id, symbol=payload.symbol.upper(), segment=payload.segment,
        side=payload.side, quantity=payload.quantity, price=price, status="EXECUTED",
    )
    db.add(order)
    db.commit()
    return {"ok": True, "executed_price": price, "wallet_balance": round(user.wallet_balance, 2)}


@orders_router.get("")
def order_history(user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    orders = db.query(models.Order).filter(models.Order.user_id == user.id).order_by(models.Order.created_at.desc()).all()
    return {"orders": [
        {
            "symbol": o.symbol, "segment": o.segment, "side": o.side, "quantity": o.quantity,
            "price": o.price, "status": o.status, "created_at": o.created_at.isoformat(),
        } for o in orders
    ]}
