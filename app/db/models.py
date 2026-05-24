"""SQLModel 数据库模型。"""

from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field


class JobRecord(SQLModel, table=True):
    """任务记录表。"""
    __tablename__ = "jobs"

    job_id: str = Field(primary_key=True)
    status: str = Field(default="pending")
    current_step: str = Field(default="")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    input_payload: str = Field(default="{}")  # JSON string
    error_message: str = Field(default="")
    output_dir: str = Field(default="")
    artifacts_json: str = Field(default="{}")  # JSON string of ArtifactManifest

