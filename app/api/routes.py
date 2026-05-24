"""FastAPI 路由 — 任务管理 API。"""

import json
import asyncio
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app.db.engine import get_engine
from app.db.models import JobRecord
from app.models.schemas import GenerationRequest, ArtifactManifest
from app.services.pipeline import Pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


class CreateJobResponse(BaseModel):
    job_id: str
    status: str
    output_dir: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    current_step: str
    error_message: str
    created_at: str
    updated_at: str
    artifacts: dict | None = None


class RerunRequest(BaseModel):
    from_step: str = "search_knowledge"


def _get_record(job_id: str) -> JobRecord:
    engine = get_engine()
    with Session(engine) as session:
        record = session.get(JobRecord, job_id)
        if not record:
            raise HTTPException(404, f"任务不存在: {job_id}")
        return record


async def _run_pipeline(job_id: str, from_step: str | None = None):
    """后台执行 pipeline。"""
    try:
        await asyncio.to_thread(_run_pipeline_sync, job_id, from_step)
    except Exception as e:
        logger.exception("Pipeline 执行失败: %s", e)


def _run_pipeline_sync(job_id: str, from_step: str | None = None):
    """Run the async pipeline inside a worker thread."""
    pipeline = Pipeline()
    asyncio.run(pipeline.run_job(job_id, from_step))


@router.post("/jobs", response_model=CreateJobResponse)
async def create_job(request: GenerationRequest):
    """创建一个生成任务。"""
    pipeline = Pipeline()
    job_id = pipeline.create_job(request)
    record = _get_record(job_id)
    return CreateJobResponse(
        job_id=job_id, status=record.status, output_dir=record.output_dir
    )


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job(job_id: str):
    """查询任务状态。"""
    record = _get_record(job_id)
    artifacts = None
    if record.artifacts_json:
        try:
            artifacts = json.loads(record.artifacts_json)
        except json.JSONDecodeError:
            pass
    return JobStatusResponse(
        job_id=record.job_id,
        status=record.status,
        current_step=record.current_step,
        error_message=record.error_message,
        created_at=str(record.created_at),
        updated_at=str(record.updated_at),
        artifacts=artifacts,
    )


@router.post("/jobs/{job_id}/run")
async def run_job(job_id: str):
    """执行或继续任务（后台运行）。"""
    _get_record(job_id)
    asyncio.create_task(_run_pipeline(job_id))
    return {"message": f"任务 {job_id} 已开始执行", "job_id": job_id}


@router.post("/jobs/{job_id}/rerun")
async def rerun_job(job_id: str, body: RerunRequest):
    """从指定步骤重新执行任务。"""
    _get_record(job_id)
    asyncio.create_task(_run_pipeline(job_id, body.from_step))
    return {"message": f"任务 {job_id} 从 {body.from_step} 重新执行", "job_id": job_id}


@router.get("/jobs/{job_id}/artifacts")
async def get_artifacts(job_id: str):
    """列出任务产物。"""
    record = _get_record(job_id)
    try:
        manifest = ArtifactManifest.model_validate_json(record.artifacts_json)
        return manifest.model_dump()
    except Exception:
        return {"job_id": job_id, "artifacts": {}}


@router.get("/health")
async def health():
    return {"status": "ok", "service": "math-video-generator"}
