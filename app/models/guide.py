from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.common.consts import DEFAULT_GUIDE_CATEGORY, DEFAULT_GUIDE_ITEM_TYPE
from app.core.database import Base


class GameGuideItem(Base):
    """【game_guide_item】用户勾选录入的游戏攻略元数据，不含正文。

    物理上挂在某一条 game_repo 上；读写按 title 精确匹配的同名主档共享。
    """

    __tablename__ = "game_guide_item"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_repo_id: Mapped[int] = mapped_column(ForeignKey("game_repo.id", ondelete="CASCADE"), index=True)

    item_type: Mapped[str] = mapped_column(String(20), default=DEFAULT_GUIDE_ITEM_TYPE)
    category: Mapped[str] = mapped_column(String(30), default=DEFAULT_GUIDE_CATEGORY)
    source: Mapped[str] = mapped_column(String(30), default="MANUAL")
    source_id: Mapped[str] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(500))
    author: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    canonical_url: Mapped[str] = mapped_column(String(800))
    cover_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cover_local_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    duration_sec: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    play_count: Mapped[int] = mapped_column(BigInteger, default=0)
    like_count: Mapped[int] = mapped_column(BigInteger, default=0)
    share_count: Mapped[int] = mapped_column(BigInteger, default=0)
    favorite_count: Mapped[int] = mapped_column(BigInteger, default=0)
    is_pinned: Mapped[int] = mapped_column(Integer, default=0)
    is_hidden: Mapped[int] = mapped_column(Integer, default=0)
    origin: Mapped[str] = mapped_column(String(20), default="manual")
    fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        UniqueConstraint("game_repo_id", "source", "source_id", name="uq_game_guide_item_source"),
        Index("ix_game_guide_item_list", "game_repo_id", "item_type", "is_hidden", "is_deleted"),
    )
