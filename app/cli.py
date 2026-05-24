"""CLI 命令行工具。"""

import asyncio
import json
import logging
import click
from pathlib import Path

from app.core.config import get_settings
from app.db.engine import init_db
from app.models.schemas import GenerationRequest
from app.services.pipeline import Pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """AI 小学三年级数学教学视频生成器 CLI"""
    init_db()


@cli.command()
@click.option("--topic", default="时分秒", help="课题名称")
@click.option("--knowledge-points", default="", help="知识点，逗号分隔（留空则自动搜索）")
@click.option("--num-slides", default=12, help="PPT页数")
@click.option("--run/--no-run", default=True, help="创建后是否立即执行")
def generate(topic: str, knowledge_points: str, num_slides: int, run: bool):
    """一键生成教学视频。"""
    kps = [k.strip() for k in knowledge_points.split(",") if k.strip()]
    request = GenerationRequest(
        topic=topic,
        knowledge_points=kps,
        num_slides=num_slides,
    )
    pipeline = Pipeline()
    job_id = pipeline.create_job(request)
    click.echo(f"任务已创建: {job_id}")

    if run:
        click.echo("开始执行...")
        manifest = asyncio.run(pipeline.run_job(job_id))
        click.echo(f"任务完成！输出目录: {manifest.output_dir}")
        click.echo(f"教案: {manifest.lesson_plan_md}")
        click.echo(f"PDF: {manifest.pdf_path}")
        click.echo(f"视频: {manifest.video_path}")


@cli.command("create-demo-job")
def create_demo_job():
    """创建一个演示任务（不执行）。"""
    request = GenerationRequest(
        topic="时分秒",
        num_slides=12,
        style="生动、适合小学生",
        voice_style="温柔、自然、普通话",
    )
    pipeline = Pipeline()
    job_id = pipeline.create_job(request)
    click.echo(f"演示任务已创建: {job_id}")
    click.echo(f"   运行: python -m app.cli run-job --job-id {job_id}")


@cli.command("run-job")
@click.option("--job-id", required=True, help="任务ID")
def run_job(job_id: str):
    """执行指定任务。"""
    pipeline = Pipeline()
    click.echo(f"执行任务: {job_id}")
    manifest = asyncio.run(pipeline.run_job(job_id))
    click.echo(f"任务完成！输出目录: {manifest.output_dir}")


@cli.command("rerun")
@click.option("--job-id", required=True, help="任务ID")
@click.option("--from-step", required=True,
              type=click.Choice(["search_knowledge", "plan_lesson", "generate_latex",
                                 "compile_pdf", "pdf_to_frames", "generate_narration",
                                 "synthesize_audio", "compose_video"]),
              help="从哪个步骤重新开始")
def rerun(job_id: str, from_step: str):
    """从指定步骤重新执行任务。"""
    pipeline = Pipeline()
    click.echo(f"从 {from_step} 重新执行任务: {job_id}")
    manifest = asyncio.run(pipeline.run_job(job_id, from_step))
    click.echo(f"任务完成！输出目录: {manifest.output_dir}")


@cli.command("list-jobs")
def list_jobs():
    """列出所有任务。"""
    from sqlmodel import Session, select
    from app.db.engine import get_engine
    from app.db.models import JobRecord

    engine = get_engine()
    with Session(engine) as session:
        records = session.exec(select(JobRecord)).all()
        if not records:
            click.echo("暂无任务")
            return
        for r in records:
            click.echo(f"  {r.job_id}  [{r.status}]  step={r.current_step}  dir={r.output_dir}")


@cli.command("list-voices")
def list_voices():
    """列出 vocu.ai 可用的声音角色。"""
    import httpx
    settings = get_settings()
    if not settings.vocu_api_key:
        click.echo("未配置 VOCU_API_KEY")
        return

    client = httpx.Client(
        base_url=settings.vocu_base_url,
        headers={"Authorization": f"Bearer {settings.vocu_api_key}"},
        timeout=30.0,
    )
    resp = client.get("/api/voice?showMarket=true")
    if resp.status_code != 200:
        click.echo(f"获取声音列表失败: {resp.status_code} {resp.text}")
        return

    data = resp.json()
    voices = data.get("data", data) if isinstance(data, dict) else data
    if not isinstance(voices, list):
        click.echo(f"意外的响应格式: {data}")
        return

    click.echo(f"共 {len(voices)} 个声音角色:\n")
    for v in voices:
        vid = v.get("idForGenerate") or v.get("id", "?")
        name = v.get("name", "未命名")
        status = v.get("status", "?")
        source = v.get("source", "?")
        click.echo(f"  ID: {vid}")
        click.echo(f"  名称: {name}")
        click.echo(f"  状态: {status}  来源: {source}")
        click.echo("")


def main():
    cli()


if __name__ == "__main__":
    main()
