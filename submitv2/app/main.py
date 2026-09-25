"""FastAPI 应用入口。"""

import logging
from fastapi import FastAPI
from app.db.engine import init_db
from app.api.routes import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title="AI 小学三年级数学教学视频生成器",
    description="自动生成教案、PPT、音频、字幕和教学视频",
    version="0.1.0",
)

app.include_router(router)


@app.on_event("startup")
def startup():
    init_db()
    logging.getLogger(__name__).info("数据库已初始化")

