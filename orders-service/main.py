from fastapi import FastAPI, Response, status, Depends, Request, HTTPException
from contextlib import asynccontextmanager
import redis.asyncio as redis
import os, httpx, logging, sys
from schemas import OrderCreate, OrderResponse

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
TARGET_URL_USERS = os.getenv("TARGET_URL_USERS", "http://users-service:8001")

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = redis.from_url(REDIS_URL, decode_responses=True)
    app.state.users_client = httpx.AsyncClient(base_url=TARGET_URL_USERS)
    yield
    await app.state.users_client.aclose()
    await app.state.redis.aclose()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger("app")

app = FastAPI(lifespan=lifespan, title="Orders Microservice", version="0.1")

async def get_redis(request: Request) -> redis.Redis:
    return request.app.state.redis

@app.get("/health", status_code=status.HTTP_200_OK)
async def healthcheck(r: redis.Redis = Depends(get_redis)):
  try:
    await r.ping()
    users_res = await app.state.users_client.get("/health", timeout=2.0)
    users_res.raise_for_status()

    return Response(content="Service is up", status_code=status.HTTP_200_OK)
  except Exception:
    logger.exception("Orders service healthcheck failed")
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Service unavailable",
    )

@app.post("/orders", response_model=OrderResponse, status_code=status.HTTP_200_OK)
async def create_order(order: OrderCreate, r: redis.Redis = Depends(get_redis)):
    try:
        users_response = await app.state.users_client.get(url=f"/users/{order.user_id}")
    except httpx.RequestError:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Users service is unavailable")

    if users_response.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if users_response.is_error:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to verify user")
    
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