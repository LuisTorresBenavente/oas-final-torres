import os
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Generator

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, Integer, Numeric, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.engine import URL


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


engine = create_engine(database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Cancha(Base):
    __tablename__ = "canchas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    deporte: Mapped[str] = mapped_column(String(80), nullable=False)
    precio_hora: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    activa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class CanchaCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    deporte: str = Field(min_length=1, max_length=80)
    precio_hora: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    activa: bool = True


class CanchaRead(CanchaCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as db:
        yield db


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="CanchaYa - Canchas", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "canchas"}


@app.get("/api/canchas", response_model=list[CanchaRead])
def list_canchas(db: Session = Depends(get_db)) -> list[Cancha]:
    return list(db.scalars(select(Cancha).order_by(Cancha.id)))


@app.post("/api/canchas", response_model=CanchaRead, status_code=status.HTTP_201_CREATED)
def create_cancha(payload: CanchaCreate, db: Session = Depends(get_db)) -> Cancha:
    cancha = Cancha(**payload.model_dump())
    db.add(cancha)
    db.commit()
    db.refresh(cancha)
    return cancha


@app.get("/api/canchas/{cancha_id}", response_model=CanchaRead)
def get_cancha(cancha_id: int, db: Session = Depends(get_db)) -> Cancha:
    cancha = db.get(Cancha, cancha_id)
    if cancha is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cancha no encontrada")
    return cancha
