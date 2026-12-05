from fastapi import FastAPI, Response, status, Depends, Request
from contextlib import asynccontextmanager
import redis.asyncio as redis
import os
from schemas import OrderCreate, OrderResponse

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = redis.from_url(REDIS_URL, decode_responses=True)
    yield
    await app.state.redis.aclose()

app = FastAPI(lifespan=lifespan, title="Orders Microservice", version="0.1")

async def get_redis(request: Request) -> redis.Redis:
    return request.app.state.redis

@app.get("/health", status_code=status.HTTP_200_OK)
async def healthcheck():
    return Response(content="Service is up")

@app.post("/orders", response_model=OrderResponse, status_code=status.HTTP_200_OK)
async def create_order(order: OrderCreate, r: redis.Redis = Depends(get_redis)):
    key = f"order:{order.user_id}:{order.item}"
    new_total = await r.incrby(key, order.qty)
    return OrderResponse(user_id=order.user_id, item=order.item, total_qty=new_total)

@app.get("/orders/{user_id}")
async def get_user_orders(user_id: int, r: redis.Redis = Depends(get_redis)):
    prefix = f"order:{user_id}:"
    keys = [key async for key in r.scan_iter(match=f"{prefix}*")]
    if not keys:
        return {"user_id": user_id, "orders": {}}

    async with r.pipeline(transaction=False) as pipe:
        for key in keys:
            pipe.get(key)
        values: list[str | None] = await pipe.execute()

    orders = {
        key.removeprefix(prefix): int(val)
        for key, val in zip(keys, values)
        if val is not None
    }
    return {"user_id": user_id, "orders": orders}