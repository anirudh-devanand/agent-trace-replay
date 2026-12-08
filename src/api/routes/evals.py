from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from api.dependencies import get_db_session, verify_api_key
from api.services.replay_schedule import ReplayNotFoundError, get_replay_detail
from shared.eval.scorer import EvalCompareReport, EvalReport, compare_evals, score_replay_steps

router = APIRouter(prefix="/v1/evals", tags=["evals"])


class EvalCompareRequest(BaseModel):
    control_replay_id: str = Field(min_length=1)
    treatment_replay_id: str = Field(min_length=1)


def _report_from_detail(detail, variant: str) -> EvalReport:
    return score_replay_steps(
        [step.model_dump() for step in detail.steps],
        replay_id=detail.replay_id,
        trace_id=detail.trace_id,
        variant=variant,
    )


@router.get("/replays/{replay_id}", response_model=EvalReport)
async def eval_replay(
    replay_id: str,
    variant: str = "control",
    session: AsyncSession = Depends(get_db_session),
    _: None = Depends(verify_api_key),
) -> EvalReport:
    try:
        detail = await get_replay_detail(session, replay_id)
    except ReplayNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="replay not found",
        ) from None
    return _report_from_detail(detail, variant)


@router.post("/compare", response_model=EvalCompareReport)
async def compare_replay_evals(
    body: EvalCompareRequest,
    session: AsyncSession = Depends(get_db_session),
    _: None = Depends(verify_api_key),
) -> EvalCompareReport:
    try:
        control = await get_replay_detail(session, body.control_replay_id)
        treatment = await get_replay_detail(session, body.treatment_replay_id)
    except ReplayNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="replay not found",
        ) from None
    return compare_evals(
        _report_from_detail(control, "control"),
        _report_from_detail(treatment, "inject"),
    )
