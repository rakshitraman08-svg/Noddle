from .database import Base, engine, SessionLocal
from . import models
from .auth import hash_pin

DEFAULT_PIN = "0000"


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = db.query(models.User).filter(models.User.username == "trader1").first()
        if not user:
            user = models.User(
                username="trader1",
                full_name="Noddle Trader",
                pin_hash=hash_pin(DEFAULT_PIN),
                wallet_balance=250000.0,
                total_deposited=250000.0,
                kyc_status="not_started",
            )
            db.add(user)
            db.commit()
            print("Seeded demo user 'trader1' with PIN 0801")
        else:
            print("Demo user already exists — skipping seed")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
