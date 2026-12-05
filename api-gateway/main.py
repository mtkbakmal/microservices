import httpx, os, logging, sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, Response, Request, status

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await users_client.aclose()
    await orders_client.aclose()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger("app")

app = FastAPI(title="Proxy Server", version="1.0", lifespan=lifespan)

TARGET_URL_USERS = os.getenv("TARGET_URL_USERS", "http://users-service:8001")
TARGET_URL_ORDERS = os.getenv("TARGET_URL_ORDERS", "http://orders-service:8002")

users_client = httpx.AsyncClient(base_url=TARGET_URL_USERS)
orders_client = httpx.AsyncClient(base_url=TARGET_URL_ORDERS)

@app.get("/health", status_code=status.HTTP_200_OK)
async def health():
    checks = {
        "users-service": False,
        "orders-service": False
    }

    try:
        users_response = await users_client.get(url="/health", timeout=2.0)
        if users_response.status_code == 200:
            checks["users-service"] = True

    except httpx.RequestError as euser:
        checks["users-service"] = False
        logger.warning("Users service error: %s", euser)

    try:
        orders_response = await orders_client.get(url="/health", timeout=2.0)
        if orders_response.status_code == 200:
            checks["orders-service"] = True

    except httpx.RequestError as eorder:
        checks["orders-service"] = False
        logger.warning("Orders service error: %s", eorder)

    if not all(checks.values()):
        return Response(content=f"Service error. Details: {checks}", status_code=status.HTTP_503_SERVICE_UNAVAILABLE)

    return Response(content=f"Service is healthy. Details: {checks}")

@app.api_route("/{path:path}", methods=["GET", "POST"], status_code=status.HTTP_200_OK)
async def proxy(request: Request, path: str):
    if path.startswith("users"):
        client = users_client
        url = f"/{path}"

    elif path.startswith("orders"):
        client = orders_client
        url = f"{path}"

    else:
        return Response(content="Unknown service endpoint", status_code=status.HTTP_404_NOT_FOUND)

    if request.url.query:
        url += f"?{request.url.query}"

    body = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)

    try:
        response = await client.request(
            method=request.method,
            url=url,
            headers=headers,
            content=body,
            timeout=10.0
        )
    except httpx.RequestError as exc:
        return Response(content=f"Proxy error {exc}", status_code=status.HTTP_502_BAD_GATEWAY)

    excluded_headers = {"content-encoding", "content-length", "transfer-encoding", "connection"}
    resp_headers = {
        k: v for k, v in response.headers.items()
        if k.lower() not in excluded_headers
    }

    return Response(
        content=response.content,
        status_code=response.status_code,
        headers=resp_headers,
    )