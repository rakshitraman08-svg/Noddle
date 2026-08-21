import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas, auth
from ..database import get_db

router = APIRouter(prefix="/api/account", tags=["account"])

PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")


@router.get("")
def get_account(user: models.User = Depends(auth.get_current_user)):
    return {
        "username": user.username,
        "full_name": user.full_name,
        "wallet_balance": round(user.wallet_balance, 2),
        "total_deposited": round(user.total_deposited, 2),
        "kyc_status": user.kyc_status,
        "pan_number": user.pan_number,
        "bank_account_number": _mask_account(user.bank_account_number),
        "bank_ifsc": user.bank_ifsc,
        "bank_name": user.bank_name,
        "bank_verified": user.bank_verified,
    }


def _mask_account(acc):
    if not acc or len(acc) < 4:
        return acc
    return "•" * (len(acc) - 4) + acc[-4:]


@router.post("/kyc")
def submit_kyc(payload: schemas.KycRequest, user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    """
    NOTE (important, read before wiring to production): real KYC for a
    broker requires a licensed verification provider (e.g. Digilocker /
    CKYC / a SEBI-approved KRA, or vendors like Digio, Signzy, Karza) —
    those need a business agreement and cannot be called from a demo app.
    This endpoint performs basic format validation only and then marks
    the user "verified" to unlock the rest of the demo flow. Swap the
    body of this function for a real KRA/Digilocker integration before
    ever handling real money or real user documents.
    """
    if not PAN_RE.match(payload.pan_number.upper()):
        raise HTTPException(status_code=400, detail="Invalid PAN format (e.g. ABCDE1234F)")
    if len(payload.aadhaar_last4) != 4 or not payload.aadhaar_last4.isdigit():
        raise HTTPException(status_code=400, detail="Enter last 4 digits of Aadhaar")

    user.full_name = payload.full_name
    user.pan_number = payload.pan_number.upper()
    user.aadhaar_last4 = payload.aadhaar_last4
    user.dob = payload.dob
    user.kyc_status = "verified"  # simulated instant-approval for demo purposes
    db.commit()
    return {"ok": True, "kyc_status": user.kyc_status}


@router.post("/bank")
def link_bank(payload: schemas.BankRequest, user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    """
    NOTE: real bank-account linking uses a penny-drop / account
    verification API (e.g. Setu, Decentro, Cashfree Verification) which
    requires merchant onboarding with a payment aggregator. This mocks
    that verification and marks the account verified immediately.
    """
    if not IFSC_RE.match(payload.bank_ifsc.upper()):
        raise HTTPException(status_code=400, detail="Invalid IFSC format")
    if not payload.bank_account_number.isdigit() or len(payload.bank_account_number) < 8:
        raise HTTPException(status_code=400, detail="Invalid account number")

    user.bank_account_number = payload.bank_account_number
    user.bank_ifsc = payload.bank_ifsc.upper()
    user.bank_name = payload.bank_name
    user.bank_verified = True
    db.commit()
    return {"ok": True, "bank_verified": True}


@router.post("/deposit")
def deposit(payload: schemas.FundsRequest, user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    """
    NOTE: real deposits go through a payment gateway (UPI/net-banking via
    Razorpay, Cashfree, etc). This directly credits the mock wallet so
    the rest of the app is testable end-to-end without a payment gateway
    account.
    """
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    user.wallet_balance += payload.amount
    user.total_deposited += payload.amount
    db.commit()
    return {"ok": True, "wallet_balance": round(user.wallet_balance, 2)}


@router.post("/withdraw")
def withdraw(payload: schemas.FundsRequest, user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    if payload.amount > user.wallet_balance:
        raise HTTPException(status_code=400, detail="Insufficient balance")
    if not user.bank_verified:
        raise HTTPException(status_code=400, detail="Link and verify a bank account first")
    user.wallet_balance -= payload.amount
    db.commit()
    return {"ok": True, "wallet_balance": round(user.wallet_balance, 2)}
