from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas, auth
from ..database import get_db

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=schemas.TokenResponse)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    if not payload.pin.isdigit() or len(payload.pin) != 4:
        raise HTTPException(status_code=400, detail="PIN must be 4 digits")

    user = db.query(models.User).filter(models.User.username == "trader1").first()
    if not user:
        raise HTTPException(status_code=500, detail="Demo user not seeded")

    if not auth.verify_pin(payload.pin, user.pin_hash):
        raise HTTPException(status_code=401, detail="Incorrect PIN")

    token = auth.create_token(user.username)
    return {"token": token, "username": user.username}
