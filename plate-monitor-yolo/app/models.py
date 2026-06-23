from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class VehicleRecord(Base):
    __tablename__ = "vehicle_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    number_plate: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    owner_name: Mapped[str] = mapped_column(String(120))
    challan_count: Mapped[int] = mapped_column(Integer, default=0)
    police_reported: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    detection_events: Mapped[list["DetectionEvent"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )


class DetectionEvent(Base):
    __tablename__ = "detection_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    number_plate_raw: Mapped[str] = mapped_column(String(64), default="")
    number_plate_normalized: Mapped[str] = mapped_column(String(32), index=True)
    ocr_confidence: Mapped[float] = mapped_column(default=0.0)
    matched_record: Mapped[bool] = mapped_column(Boolean, default=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="unknown")
    camera_source: Mapped[str] = mapped_column(String(255), default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicle_records.id"))
    vehicle: Mapped[VehicleRecord | None] = relationship(back_populates="detection_events")
