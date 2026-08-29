from datetime import date, datetime
from typing import Optional, List
from sqlalchemy import String, Integer, Float, Date, DateTime, ForeignKey, Text, Index, UniqueConstraint, and_
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.common.consts import (
    DEFAULT_PLATFORM,
    DEFAULT_MEDIA_TYPE,
    DEFAULT_REGION,
    DEFAULT_STATUS,
    DEFAULT_CURRENCY,
    DEFAULT_SOURCE,
    DEFAULT_ENTRY_TYPE,
)
from app.common.enums import SourceEnum

class GameRepo(Base):
    """【game_repo】公共游戏档案信息表"""
    __tablename__ = "game_repo"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    
    # 刮削信息
    source: Mapped[str] = mapped_column(String(50), default=DEFAULT_SOURCE, index=True)                # 数据来源 (IGDB / STEAM / RAWG / PSN / XBOX / NINTENDO / EPIC / MANUAL)
    source_id: Mapped[Optional[str]] = mapped_column(String(255), index=True, nullable=True) # 数据来源ID（在 source 内唯一，如 IGDB ID、Steam AppID）
    
    # 游戏信息
    title: Mapped[str] = mapped_column(String(255), index=True)                                  # 游戏中文名称 / 显示标题
    original_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)            # 游戏英文名称 / 原名
    age_rating: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)                # 游戏分级 (如: ESRB M / PEGI 18 / 全年龄)
    release_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)                     # 发售日期
    official_price: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)            # 官方发售指导价格 (如: $69.99 / ¥298.00)
    genres: Mapped[Optional[str]] = mapped_column(Text, nullable=True)                           # 游戏类型 JSON 数组或逗号分隔标签
    critic_rating: Mapped[Optional[float]] = mapped_column(Float, nullable=True)                # MC评分 / 媒体综合评分 (0-100)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)                         # 游戏剧情介绍与世界观
    
    # 制作信息
    developer: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)               # 游戏制作厂商（Steam 等来源可能拼接多家工作室）
    publisher: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)               # 游戏发行厂商（Steam 等来源可能拼接多家发行商）
    director: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)                 # 制作人 / 游戏总监
    protagonist: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)              # 核心主角 / 领衔人物
    franchise: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)                # 所属系列 / 宇宙
    
    # 游玩信息
    story_duration: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)           # 主线时长 (如: 约 35 小时)
    completion_duration: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)      # 白金/全收集时长 (如: 约 80 小时)
    
    # 素材信息
    cover_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)                # 竖版海报封面 URL
    cover_local_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)         # 本地缓存封面相对路径
    banner_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)               # 16:9 全景横幅网络 URL
    banner_local_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)        # 本地缓存横幅相对路径
    screenshots: Mapped[Optional[Text]] = mapped_column(Text, nullable=True)                    # 4K 剧照 JSON 列表
    
    # 保留字段
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted: Mapped[int] = mapped_column(Integer, default=0, index=True)                      # 逻辑标记（0-未删除 1-删除）
    
    # 关联用户的具体收藏副本
    collections: Mapped[List["GameUserRepo"]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        lazy="selectin",
        primaryjoin=lambda: and_(GameRepo.id == GameUserRepo.game_repo_id, GameUserRepo.is_deleted == 0),
        foreign_keys=lambda: [GameUserRepo.game_repo_id],
    )

    __table_args__ = (
        UniqueConstraint("source", "source_id", name="uq_game_repo_source_source_id"),
    )

    @property
    def igdb_id(self) -> Optional[int]:
        if self.source_id and str(self.source_id).isdigit():
            return int(self.source_id)
        return None

    @igdb_id.setter
    def igdb_id(self, val: Optional[int]):
        if val is not None:
            self.source_id = str(val)
            if not self.source or self.source == DEFAULT_SOURCE:
                self.source = SourceEnum.IGDB.value


class GameUserRepo(Base):
    """【game_user_repo】用户的游戏藏品与游玩记录表"""
    __tablename__ = "game_user_repo"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_repo_id: Mapped[int] = mapped_column(ForeignKey("game_repo.id", ondelete="CASCADE"), index=True)

    # 基本信息
    platform: Mapped[str] = mapped_column(String(50), default=DEFAULT_PLATFORM, index=True)     # 所属平台
    region: Mapped[str] = mapped_column(String(50), default=DEFAULT_REGION)                     # 发行区服
    purchase_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)                  # 入手日期
    media_type: Mapped[str] = mapped_column(String(50), default=DEFAULT_MEDIA_TYPE)             # 介质版本
    purchase_platform: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)       # 入手渠道
    reference_price: Mapped[float] = mapped_column(Float, default=0.0)                          # 参考价格（由同步源或人工维护，不代表实际支付金额）
    purchase_currency: Mapped[str] = mapped_column(String(10), default=DEFAULT_CURRENCY)        # 币种
    
    # 游玩信息
    status: Mapped[str] = mapped_column(String(30), default=DEFAULT_STATUS, index=True)         # 游玩状态 (unplayed未开始, playing游玩中, completed已通关, platinum已白金, abandoned已弃坑, sold已出售)
    play_hours: Mapped[Optional[float]] = mapped_column(Float, default=0.0)                    # 游玩时长(小时)
    storage_box: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)             # 实体卡收纳盒位
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)                           # 评语 / 备忘录
    
    # 入库方式
    entry_type: Mapped[str] = mapped_column(String(30), default=DEFAULT_ENTRY_TYPE, index=True)           # 入库方式 (manual: 手动录入, sync: 平台自动同步)
    # 同步平台返回的稳定外部 ID。同步对账只能使用它，不能借用公共游戏主档的来源 ID 或标题。
    sync_external_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    
    # 保留字段
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted: Mapped[int] = mapped_column(Integer, default=0, index=True)                      # 逻辑标记（0-未删除 1-删除）

    __table_args__ = (
        Index("ix_game_user_repo_platform_sync_external_id", "platform", "sync_external_id"),
        UniqueConstraint("platform", "sync_external_id", "entry_type", name="uq_game_user_repo_sync_identity"),
    )

    game: Mapped["GameRepo"] = relationship(back_populates="collections")

    # 兼容旧属性名
    @property
    def game_id(self) -> int:
        return self.game_repo_id

    @game_id.setter
    def game_id(self, val: int):
        self.game_repo_id = val

