from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import select, delete
from db.database import SessionDep, engine, Base
from db.models import User
from schemas import UserCreate, UserRead
from security.security import get_password_hash, verify_password
import logging, sys
from uuid import uuid4

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Tables in metadata BEFORE create_all: {Base.metadata.tables.keys()}")
    async with engine.connect() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info(f"Tables in metadata AFTER create_all: {Base.metadata.tables.keys()}")
    yield
    await engine.dispose()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger("app")

app = FastAPI(lifespan=lifespan, title="Users Microservice", version="1.0")

@app.get("/health", status_code=status.HTTP_200_OK)
async def healthcheck(session: SessionDep):
  """Creates a new healthcheck user and deletes it. If succesful returns status code 200"""

  suffix = uuid4().hex[:8]
  try:
    health_user = User(
        username=f"healthcheck_{suffix}",
        email=f"health_{suffix}@check.com",
        hashed_password="health",
    )
    session.add(health_user)
    await session.commit()
    await session.refresh(health_user)

    stmt = delete(User).where(User.id == health_user.id).returning(User.id)
    result = await session.execute(stmt)
    deleted_id = result.scalar_one_or_none()

    if deleted_id is None:
      await session.rollback()
      raise HTTPException(
          status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
          detail="Service unavailable",
      )

    await session.commit()
    return Response(content="Service is up", status_code=status.HTTP_200_OK)
  except HTTPException as exc:
    logger.exception(f"healthcheck failed(http): {exc}")
    raise
  except Exception as exc:
    logger.exception(f"healthcheck failed: {exc}")
    await session.rollback()
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=f"Service unavailable",
    )

@app.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(user_data: UserCreate, session: SessionDep):
    """Creates a new user if the same email is not already in use."""

    result = await session.execute(select(User).where(User.email == user_data.email))
    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Similar email already exists")
    
    hashed_password = get_password_hash(user_data.password)
    new_user = User(username=user_data.username, email=user_data.email, hashed_password=hashed_password)
    session.add(new_user)
    await session.commit()
    await session.refresh(new_user)
    return new_user

@app.get("/users", response_model=list[UserRead], status_code=status.HTTP_200_OK)
async def get_users(session: SessionDep):
    """Returns all the users."""

    result = await session.execute(select(User))
    return result.scalars().all()

@app.get("/users/{id}", response_model=UserRead, status_code=status.HTTP_200_OK)
async def get_user(user_id: int, session: SessionDep):
    """Returns a certaim user."""
    
    user = await session.get(User, user_id)

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user