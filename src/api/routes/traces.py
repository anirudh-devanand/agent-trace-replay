from fastapi import APIRouter, Depends, HTTPException, status
from prometheus_client import Counter
from sqlalchemy.ext.asyncio import AsyncSession

from api.dependencies import get_db_session, get_kafka_producer, verify_api_key
from api.services.manifest_query import ManifestNotFoundError, get_manifest_detail
from api.services.replay_schedule import list_replays
from api.services.trace_ingest import (
    TraceNotFoundError,
    get_trace_detail,
    ingest_trace,
    list_traces,
)
from shared.kafka.producer import KafkaEventProducer
from shared.schemas.manifest import ManifestDetailResponse
from shared.schemas.replay import ReplayListResponse
from shared.schemas.trace import (
    TraceDetailResponse,
    TraceIngestRequest,
    TraceIngestResponse,
    TraceListResponse,
)

router = APIRouter(prefix="/v1/traces", tags=["traces"])

TRACE_INGESTION_TOTAL = Counter(
    "trace_ingestion_total",
    "Trace ingestion requests",
    ["status"],
)
TRACE_INGESTION_DUPLICATES_TOTAL = Counter(
    "trace_ingestion_duplicates_total",
    "Duplicate trace events ignored during ingestion",
)


@router.get("", response_model=TraceListResponse)
async def list_trace_jobs(
    limit: int = 50,
    session: AsyncSession = Depends(get_db_session),
    _: None = Depends(verify_api_key),
) -> TraceListResponse:
    return await list_traces(session, limit=min(max(limit, 1), 100))


@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED, response_model=TraceIngestResponse)
async def ingest_trace_events(
    body: TraceIngestRequest,
    session: AsyncSession = Depends(get_db_session),
    producer: KafkaEventProducer = Depends(get_kafka_producer),
    _: None = Depends(verify_api_key),
) -> TraceIngestResponse:
    try:
        response = await ingest_trace(session, producer, body)
        TRACE_INGESTION_TOTAL.labels(status="success").inc()
        TRACE_INGESTION_DUPLICATES_TOTAL.inc(response.duplicates_ignored)
        return response
    except Exception:
        TRACE_INGESTION_TOTAL.labels(status="error").inc()
        await session.rollback()
        raise


@router.get("/{trace_id}/manifest", response_model=ManifestDetailResponse)
async def get_trace_manifest(
    trace_id: str,
    session: AsyncSession = Depends(get_db_session),
    _: None = Depends(verify_api_key),
) -> ManifestDetailResponse:
    try:
        return await get_manifest_detail(session, trace_id)
    except ManifestNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="manifest not found",
        ) from None


@router.get("/{trace_id}/replays", response_model=ReplayListResponse)
async def get_trace_replays(
    trace_id: str,
    limit: int = 20,
    session: AsyncSession = Depends(get_db_session),
    _: None = Depends(verify_api_key),
) -> ReplayListResponse:
    return await list_replays(session, trace_id=trace_id, limit=min(max(limit, 1), 100))


@router.get("/{trace_id}", response_model=TraceDetailResponse)
async def get_trace(
    trace_id: str,
    session: AsyncSession = Depends(get_db_session),
    _: None = Depends(verify_api_key),
) -> TraceDetailResponse:
    try:
        return await get_trace_detail(session, trace_id)
    except TraceNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="trace not found") from None
