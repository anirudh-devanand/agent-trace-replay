from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from sqlalchemy import text

from api.routes.evals import router as evals_router
from api.routes.replays import router as replays_router
from api.routes.traces import router as traces_router
from shared.config import get_settings
from shared.db.session import engine
from shared.kafka.health import check_kafka_connection
from shared.kafka.producer import KafkaEventProducer

REQUESTS_TOTAL = Counter("http_requests_total", "Total HTTP requests", ["endpoint", "method"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    producer = KafkaEventProducer(settings)
    app.state.kafka_producer = producer
    yield
    producer.flush()


app = FastAPI(
    title="Agent Trace Replay Platform",
    version="0.1.0",
    description="Ingest tool-call traces and replay failures in isolated workers.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(traces_router)
app.include_router(replays_router)
app.include_router(evals_router)


@app.get("/health")
async def health() -> dict[str, str]:
    REQUESTS_TOTAL.labels(endpoint="/health", method="GET").inc()
    return {"status": "ok"}


@app.get("/ready")
async def ready() -> JSONResponse:
    REQUESTS_TOTAL.labels(endpoint="/ready", method="GET").inc()
    settings = get_settings()
    checks: dict[str, str] = {}

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as exc:
        checks["postgres"] = str(exc)

    kafka_ok, kafka_msg = check_kafka_connection(settings)
    checks["kafka"] = kafka_msg if kafka_ok else kafka_msg

    all_ok = checks.get("postgres") == "ok" and kafka_ok
    status_code = 200 if all_ok else 503
    return JSONResponse(
        status_code=status_code,
        content={"status": "ready" if all_ok else "not_ready", "checks": checks},
    )


@app.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
