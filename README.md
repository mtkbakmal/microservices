# Microservices Architecture
My little project for learning DevOps and Development.
There is a reverse proxy handling all the requests and forwarding them to one of the two microservices.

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
