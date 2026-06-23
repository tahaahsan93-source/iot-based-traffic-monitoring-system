from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.models import Base, VehicleRecord


engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    seed_demo_data()


def seed_demo_data() -> None:
    demo_records = [
        VehicleRecord(
            number_plate="ABC123",
            owner_name="Ali Khan",
            challan_count=0,
            police_reported=False,
            notes="Clear vehicle record.",
        ),
        VehicleRecord(
            number_plate="LEA1234",
            owner_name="Sana Iqbal",
            challan_count=3,
            police_reported=False,
            notes="Multiple unpaid traffic challans.",
        ),
        VehicleRecord(
            number_plate="KHI9876",
            owner_name="Usman Raza",
            challan_count=1,
            police_reported=True,
            notes="Police report attached. Manual verification required.",
        ),
    ]

    with SessionLocal() as session:
        existing_plate = session.execute(select(VehicleRecord.number_plate)).scalars().first()
        if existing_plate:
            return

        session.add_all(demo_records)
        session.commit()
