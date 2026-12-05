from fastapi import FastAPI, Response, status
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield

app = FastAPI(lifespan=lifespan, title="Orders Microservice", version="0.1")

@app.get("/health", status_code=status.HTTP_200_OK)
async def healthcheck():
    return Response(content="Service is up")