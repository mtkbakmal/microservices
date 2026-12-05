from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import select
from db.database import SessionDep, engine, Base
from models import User
from schemas import UserCreate, UserRead

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()

app = FastAPI(lifespan=lifespan, title="Users Microservice", version="0.1")

@app.get("/health", status_code=status.HTTP_200_OK)
async def healthcheck():
    return Response(content="Service is up")

@app.post("/users", response_model=UserRead)
async def create_user(user_data: UserCreate, session: SessionDep):
    new_user = User(username=user_data.username, password=user_data.password)
    session.add(new_user)
    await session.commit()
    await session.refresh(new_user)
    return new_user

@app.get("/users", response_model=list[UserRead])
async def get_users(session: SessionDep):
    result = await session.execute(select(User))
    return result.scalars().all()

@app.get("/users/{id}", response_model=list[UserRead])
async def get_user(user_id: int, session: SessionDep):
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user

