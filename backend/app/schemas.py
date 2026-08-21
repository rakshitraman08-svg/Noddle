from typing import Optional, List
from pydantic import BaseModel


class LoginRequest(BaseModel):
    pin: str


class TokenResponse(BaseModel):
    token: str
    username: str


class SwipeRequest(BaseModel):
    symbol: str
    action: str  # LIKE | SKIP


class OrderRequest(BaseModel):
    symbol: str
    segment: str = "equity"  # equity | fno
    side: str  # BUY | SELL
    quantity: float
    price: Optional[float] = None  # None = market order, uses live LTP


class KycRequest(BaseModel):
    full_name: str
    pan_number: str
    aadhaar_last4: str
    dob: str


class BankRequest(BaseModel):
    bank_account_number: str
    bank_ifsc: str
    bank_name: str


class FundsRequest(BaseModel):
    amount: float
