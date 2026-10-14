import httpx
from contextlib import asynccontextmanager
from fastapi import FastAPI, Response, Request, status

#TODO придумать лайфспан
@asynccontextmanager
async def lifespan(app: FastAPI):

    yield


app = FastAPI(title="Proxy Server", version="0.1", lifespan=lifespan)

TARGET_URL_USERS = "http://127.0.0.1:8001"
TARGET_URL_ORDERS = "http://127.0.0.1:8002"

users_client = httpx.AsyncClient(base_url=TARGET_URL_USERS)
orders_client = httpx.AsyncClient(base_url=TARGET_URL_ORDERS)

@app.api_route("/{path:path}", methods=["GET", "POST"])
async def proxy(request: Request, path: str):
    if path.startswith("users"):
        client = users_client
        url = path

    elif path.startswith("orders"):
        client = orders_client
        url = path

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

    return Response(
        content=response.content,
        status_code=response.status_code,
        headers=dict(response.headers)
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app=app, host="127.0.0.1", port=8000)
