# Microservices Architecture

My little project for learning DevOps and Development.

Three independent services working simultaneously with Docker containerization and Docker Compose orchestration.
The system should support basic users and orders control through a single entry point(api-gateway).

## Architecture

| Component | Type | Stack | Port | Exposed Port |
|---|---|---|---|---|
| api-gateway | microservice | FastAPI+httpx | 8080 | 8080 |
| users-service | microservice | FastAPI+asyncpg | 8001 | - |
| orders-service | microservice | FastAPI+redis | 8002 | - |
| postgres | infrastructure | PostgreSQL 18 | 5432 | - |
| redis | infrastructure | redis 7 | 6379 | - |

## Installation

1. Setup the environment
``` bash
git clone https://github.com/mtkbakmal/microservices.git
cd microservices/
cp .env.example .env
```
Put the right secrets into the .env

2. Run Docker Compose
``` bash
docker compose up --build -d
```

3. How to use.
``` bash
curl -i -X POST http://localhost:8080/users \
  -H "Content-Type: application/json" \
  -d '{
    "username": "alex",
    "email": "abc@gmail.com",
    "password": "1234"
  }'

curl -i http://localhost:8080/users
```
or use Postman