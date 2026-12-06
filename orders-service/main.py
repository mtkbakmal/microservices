from fastapi import FastAPI, Response, status, Depends, Request, HTTPException
from contextlib import asynccontextmanager
import redis.asyncio as redis
import os, httpx, logging, sys
from schemas import OrderCreate, OrderResponse, OrderListResponse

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

app = FastAPI(lifespan=lifespan, title="Orders Microservice", version="1.0")

async def get_redis(request: Request) -> redis.Redis:
    return request.app.state.redis

@app.get("/health", status_code=status.HTTP_200_OK)
async def healthcheck(r: redis.Redis = Depends(get_redis)):
  """Pings redis and logs if catches an exception."""

  try:
    await r.ping()
    return Response(content="Service is up", status_code=status.HTTP_200_OK)
  except Exception as exc:
    logger.exception(f"Orders service healthcheck failed: {exc}")
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Service unavailable",
    )

@app.post("/orders", response_model=OrderResponse, status_code=status.HTTP_200_OK)
async def create_order(order: OrderCreate, r: redis.Redis = Depends(get_redis)):
    """Creates an order and returns an OrderResponse class."""

    try:
        users_response = await app.state.users_client.get(url=f"/users/{order.user_id}")
    except httpx.RequestError as err:
        logger.error(f"request error: {err}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Users service is unavailable")

    if users_response.status_code != 200:
        raise HTTPException(502, "Failed to verify user")
    
    key = f"order:{order.user_id}:{order.item}"
    new_total = await r.incrby(key, order.qty)
    return OrderResponse(user_id=order.user_id, item=order.item, total_qty=new_total)

@app.get("/orders/{user_id}", response_model=OrderListResponse)
async def get_user_orders(user_id: int, r: redis.Redis = Depends(get_redis)):
    """Returns all the orders of a certain user."""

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