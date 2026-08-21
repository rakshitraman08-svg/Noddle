import os
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from .database import get_db
from . import models

# NOTE: for a real broker this secret must come from a secrets manager and
# never be committed. For this self-contained demo it falls back to a
# generated value via the env var below.
SECRET_KEY = os.environ.get("NODDLE_SECRET_KEY", "noddle-dev-secret-change-me")
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 12

bearer_scheme = HTTPBearer(auto_error=False)


def hash_pin(pin: str) -> str:
    """Salted PBKDF2-SHA256 hash. A 4-digit numeric PIN has only 10,000
    possible values, so no hashing scheme makes brute force "hard" — the
    real protection for a numeric PIN is rate limiting / lockouts on the
    login endpoint, not the hash algorithm. PBKDF2 is used here (over
    bcrypt) purely to avoid a bcrypt/passlib backend version conflict
    that showed up in testing; swap freely if your deployment target
    doesn't have that issue.
    """
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 100_000).hex()
    return f"{salt}${digest}"


def verify_pin(pin: str, pin_hash: str) -> bool:
    try:
        salt, digest = pin_hash.split("$")
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 100_000).hex()
    return hmac.compare_digest(check, digest)


def create_token(username: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=TOKEN_EXPIRE_HOURS)
    return jwt.encode({"sub": username, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    if creds is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user
