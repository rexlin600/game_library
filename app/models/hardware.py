from datetime import date, datetime
from typing import Optional, List
from sqlalchemy import String, Integer, Float, Date, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.common.consts import (
    DEFAULT_HARDWARE_CATEGORY,
    DEFAULT_HARDWARE_STATUS,
    DEFAULT_HARDWARE_CONDITION,
    DEFAULT_HARDWARE_PURCHASE_CHANNEL,
    DEFAULT_CURRENCY,
    DEFAULT_SOURCE,
)

class GameHardware(Base):
    """【game_hardware】公共硬件设备档案信息表"""
    __tablename__ = "game_hardware"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    
    # 刮削信息
    source: Mapped[str] = mapped_column(String(50), default=DEFAULT_SOURCE, index=True)                # 硬件来源 (MANUAL / RAWG / OFFICIAL)
    source_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True, index=True, nullable=True) # 硬件来源ID（唯一值）
    
    # 基本信息
    name: Mapped[str] = mapped_column(String(255), index=True)                                  # 硬件中文名称 (如: PlayStation 5 Pro)
    original_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)            # 硬件英文名称 / 官方原名 (如: Sony PlayStation 5 Pro Console)
    category: Mapped[str] = mapped_column(String(50), index=True, default=DEFAULT_HARDWARE_CATEGORY) # 硬件分类 (主机, PC/掌机, 手柄, 键鼠, 其他)
    model_version: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)           # 硬件型号 (如: CFI-7000B, 2TB 光驱版)
    color: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)                     # 外观颜色 (如: 极光白, 午夜黑)
    brand: Mapped[str] = mapped_column(String(100), index=True, default="Sony")                # 品牌厂商 (如: Sony, Nintendo, Microsoft, Razer, 8BitDo)
    release_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)                  # 官方发售日期
    official_price: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)            # 官方发售价格 (如: $699.99 / 5,780 HKD)
    specs: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)                    # 核心特性与规格 (如: 2TB SSD / PSSR超分 / Wi-Fi 7)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)                         # 硬件简介与亮点
    
    # 素材信息
    cover_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)                # 封面 URL
    cover_local_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)         # 本地缓存封面相对路径
    banner_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)               # 宽屏网络 URL
    banner_local_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)        # 本地缓存宽屏相对路径
    photos: Mapped[Optional[Text]] = mapped_column(Text, nullable=True)                         # 实物高清 JSON 图集
    
    # 保留字段
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted: Mapped[int] = mapped_column(Integer, default=0, index=True)                      # 逻辑标记（0-未删除 1-删除）

    # 关联用户的具体持有硬件资产
    assets: Mapped[List["GameUserHardware"]] = relationship(
        back_populates="hardware",
        cascade="all, delete-orphan",
        lazy="selectin"
    )


class GameUserHardware(Base):
    """【game_user_hardware】用户拥有的硬件资产与设备表"""
    __tablename__ = "game_user_hardware"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_hardware_id: Mapped[int] = mapped_column(ForeignKey("game_hardware.id", ondelete="CASCADE"), index=True)

    # 基本信息
    purchase_platform: Mapped[str] = mapped_column(String(100), default=DEFAULT_HARDWARE_PURCHASE_CHANNEL)              # 入手渠道
    purchase_price: Mapped[float] = mapped_column(Float, default=0.0)                           # 入手价格
    purchase_currency: Mapped[str] = mapped_column(String(10), default=DEFAULT_CURRENCY)                   # 货币单位
    purchase_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)                  # 入手日期
    condition: Mapped[str] = mapped_column(String(50), default=DEFAULT_HARDWARE_CONDITION)      # 成色 (全新未拆, 99新/仅拆封, 95新, etc.)
    serial_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)            # 序列号 / SN 码
    status: Mapped[str] = mapped_column(String(50), default=DEFAULT_HARDWARE_STATUS, index=True) # 状态 (active主力在用, idle闲置吃灰, collected箱说全收藏, sold已出售)
    storage_location: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)        # 摆放/收纳位置
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)                            # 体验评语 / 保修备忘
    
    # 保留字段
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted: Mapped[int] = mapped_column(Integer, default=0, index=True)                      # 逻辑标记（0-未删除 1-删除）

    # 关联硬件主档案
    hardware: Mapped["GameHardware"] = relationship(back_populates="assets")

    # 兼容旧属性名
    @property
    def hardware_id(self) -> int:
        return self.game_hardware_id

    @hardware_id.setter
    def hardware_id(self, val: int):
        self.game_hardware_id = val


