"""数据库引擎与会话管理。"""

from sqlmodel import SQLModel, Session, create_engine
from app.core.config import get_settings


def get_engine():
    settings = get_settings()
    settings.db_path  # ensure dir exists
    return create_engine(settings.resolved_database_url, echo=False)


def init_db():
    """创建所有表。"""
    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    return engine


def get_session():
    """获取数据库会话。"""
    engine = get_engine()
    with Session(engine) as session:
        yield session
