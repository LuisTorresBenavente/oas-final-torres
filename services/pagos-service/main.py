import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal
from typing import Generator

import httpx
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, Integer, Numeric, String, create_engine, select
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


def database_url() -> URL:
    required = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError(f"Missing database configuration: {', '.join(missing)}")
    return URL.create(
        "postgresql+psycopg2",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        database=os.environ["DB_NAME"],
    )


RESERVAS_SERVICE_URL = os.getenv("RESERVAS_SERVICE_URL")
if not RESERVAS_SERVICE_URL:
    raise RuntimeError("Missing environment variable: RESERVAS_SERVICE_URL")

engine = create_engine(database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Pago(Base):
    __tablename__ = "pagos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reserva_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    monto: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    metodo: Mapped[str] = mapped_column(String(50), nullable=False)
    estado: Mapped[str] = mapped_column(String(30), nullable=False, default="APROBADO")
    fecha_pago: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PagoCreate(BaseModel):
    reserva_id: int = Field(gt=0)
    monto: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    metodo: str = Field(min_length=1, max_length=50)


class PagoRead(PagoCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    estado: str
    fecha_pago: datetime


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as db:
        yield db


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="CanchaYa - Pagos", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "pagos"}


@app.get("/api/pagos", response_model=list[PagoRead])
def list_pagos(db: Session = Depends(get_db)) -> list[Pago]:
    return list(db.scalars(select(Pago).order_by(Pago.id)))


@app.post("/api/pagos", response_model=PagoRead, status_code=status.HTTP_201_CREATED)
def create_pago(payload: PagoCreate, db: Session = Depends(get_db)) -> Pago:
    try:
        response = httpx.patch(
            f"{RESERVAS_SERVICE_URL.rstrip('/')}/api/reservas/{payload.reserva_id}/confirmar",
            timeout=5.0,
        )
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo confirmar la reserva",
        ) from exc

    if response.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserva no encontrada")
    if not response.is_success:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="El servicio de reservas no pudo confirmar la reserva",
        )

    pago = Pago(
        **payload.model_dump(),
        estado="APROBADO",
        fecha_pago=datetime.now(timezone.utc),
    )
    db.add(pago)
    db.commit()
    db.refresh(pago)
    return pago
