from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, default="trader1")
    full_name = Column(String, default="Noddle Trader")
    pin_hash = Column(String, nullable=False)

    # Account / wallet
    wallet_balance = Column(Float, default=250000.0)   # mock funds available
    total_deposited = Column(Float, default=250000.0)

    # KYC (mock — see note in kyc router)
    kyc_status = Column(String, default="not_started")  # not_started | pending | verified | rejected
    pan_number = Column(String, nullable=True)
    aadhaar_last4 = Column(String, nullable=True)
    dob = Column(String, nullable=True)

    # Bank details (mock)
    bank_account_number = Column(String, nullable=True)
    bank_ifsc = Column(String, nullable=True)
    bank_name = Column(String, nullable=True)
    bank_verified = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)

    holdings = relationship("Holding", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    swipes = relationship("Swipe", back_populates="user", cascade="all, delete-orphan")


class Holding(Base):
    __tablename__ = "holdings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    symbol = Column(String, index=True)
    segment = Column(String, default="equity")  # equity | fno
    quantity = Column(Float, default=0)
    avg_price = Column(Float, default=0)

    user = relationship("User", back_populates="holdings")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    symbol = Column(String, index=True)
    segment = Column(String, default="equity")  # equity | fno
    side = Column(String)  # BUY | SELL
    quantity = Column(Float)
    price = Column(Float)
    status = Column(String, default="EXECUTED")
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="orders")


class Swipe(Base):
    __tablename__ = "swipes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    symbol = Column(String, index=True)
    action = Column(String)  # LIKE | SKIP
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="swipes")
