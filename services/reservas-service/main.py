import os
from contextlib import asynccontextmanager
from datetime import date, time
from typing import Generator

import httpx
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Date, Integer, String, Time, create_engine, select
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


CANCHAS_SERVICE_URL = os.getenv("CANCHAS_SERVICE_URL")
if not CANCHAS_SERVICE_URL:
    raise RuntimeError("Missing environment variable: CANCHAS_SERVICE_URL")

engine = create_engine(database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Reserva(Base):
    __tablename__ = "reservas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    cancha_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    cliente: Mapped[str] = mapped_column(String(120), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    hora: Mapped[time] = mapped_column(Time, nullable=False)
    estado: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDIENTE")


class ReservaCreate(BaseModel):
    cancha_id: int = Field(gt=0)
    cliente: str = Field(min_length=1, max_length=120)
    fecha: date
    hora: time


class ReservaRead(ReservaCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    estado: str


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as db:
        yield db


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="CanchaYa - Reservas", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "reservas"}


@app.get("/api/reservas", response_model=list[ReservaRead])
def list_reservas(db: Session = Depends(get_db)) -> list[Reserva]:
    return list(db.scalars(select(Reserva).order_by(Reserva.id)))


@app.post("/api/reservas", response_model=ReservaRead, status_code=status.HTTP_201_CREATED)
def create_reserva(payload: ReservaCreate, db: Session = Depends(get_db)) -> Reserva:
    try:
        response = httpx.get(
            f"{CANCHAS_SERVICE_URL.rstrip('/')}/api/canchas/{payload.cancha_id}",
            timeout=5.0,
        )
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo validar la cancha",
        ) from exc

    if response.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cancha no encontrada")
    if not response.is_success:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="El servicio de canchas no pudo validar la cancha",
        )

    reserva = Reserva(**payload.model_dump(), estado="PENDIENTE")
    db.add(reserva)
    db.commit()
    db.refresh(reserva)
    return reserva


@app.patch("/api/reservas/{reserva_id}/confirmar", response_model=ReservaRead)
def confirm_reserva(reserva_id: int, db: Session = Depends(get_db)) -> Reserva:
    reserva = db.get(Reserva, reserva_id)
    if reserva is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserva no encontrada")
    reserva.estado = "CONFIRMADA"
    db.commit()
    db.refresh(reserva)
    return reserva
