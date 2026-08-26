from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from app.common.enums import (
    HardwareCategoryEnum,
    HardwareStatusEnum,
    HardwareConditionEnum,
    CurrencyEnum
)
from app.common.consts import (
    DEFAULT_HARDWARE_CATEGORY,
    DEFAULT_HARDWARE_STATUS,
    DEFAULT_HARDWARE_CONDITION
)

# --- 硬件刮削候选 Schema ---
class ScrapedHardwareItem(BaseModel):
    name: str
    original_name: Optional[str] = None
    category: HardwareCategoryEnum = HardwareCategoryEnum.CONSOLE
    brand: str = "Sony"
    model_version: Optional[str] = None
    color: Optional[str] = None
    release_date: Optional[date] = None
    official_price: Optional[str] = None
    specs: Optional[str] = None
    summary: Optional[str] = None
    cover_url: Optional[str] = None
    banner_url: Optional[str] = None
    photos: Optional[str] = None
    source: Optional[str] = "MANUAL"
    source_id: Optional[str] = None

# --- 硬件个人资产 (GameUserHardware / HardwareAsset) Schema ---
class HardwareAssetBase(BaseModel):
    condition: HardwareConditionEnum = Field(default=HardwareConditionEnum.BRAND_NEW, description="成色枚举")
    purchase_price: float = Field(default=0.0, ge=0.0, description="入手价格 (CNY)")
    purchase_currency: CurrencyEnum = Field(default=CurrencyEnum.CNY, description="币种")
    purchase_platform: str = Field(default="京东自营", min_length=1, description="入手渠道")
    purchase_date: Optional[date] = Field(None, description="入手日期")
    serial_number: Optional[str] = Field(None, description="SN序列号")
    status: HardwareStatusEnum = Field(default=HardwareStatusEnum.ACTIVE, description="服役状态枚举")
    storage_location: Optional[str] = Field(None, description="收纳/摆放位置")
    notes: Optional[str] = Field(None, description="体验评语/备忘")

class HardwareAssetCreate(HardwareAssetBase):
    pass

class HardwareAssetUpdate(BaseModel):
    condition: Optional[HardwareConditionEnum] = None
    purchase_price: Optional[float] = Field(None, ge=0.0)
    purchase_currency: Optional[CurrencyEnum] = None
    purchase_platform: Optional[str] = None
    purchase_date: Optional[date] = None
    serial_number: Optional[str] = None
    status: Optional[HardwareStatusEnum] = None
    storage_location: Optional[str] = None
    notes: Optional[str] = None
    source: Optional[str] = None
    source_id: Optional[str] = None

class HardwareAssetRead(HardwareAssetBase):
    id: int
    hardware_id: int
    created_at: datetime
    updated_at: datetime
    is_deleted: int = 0

    class Config:
        from_attributes = True

# --- 硬件主档案 (GameHardware / Hardware) Schema ---
class HardwareBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="设备名称")
    original_name: Optional[str] = Field(None, max_length=255, description="官方英文/原名")
    category: HardwareCategoryEnum = Field(default=HardwareCategoryEnum.CONSOLE, description="设备分类枚举")
    brand: str = Field(default="Sony", min_length=1, max_length=100, description="制造厂商/品牌")
    model_version: Optional[str] = Field(None, max_length=100, description="具体型号版本")
    color: Optional[str] = Field(None, max_length=50, description="外观颜色")
    release_date: Optional[date] = None
    official_price: Optional[str] = None
    specs: Optional[str] = None
    summary: Optional[str] = None
    cover_url: Optional[str] = None
    banner_url: Optional[str] = None
    photos: Optional[str] = None
    source: Optional[str] = "MANUAL"
    source_id: Optional[str] = None

class HardwareCreate(HardwareBase):
    asset: HardwareAssetCreate

class HardwareUpdate(BaseModel):
    name: Optional[str] = None
    original_name: Optional[str] = None
    category: Optional[HardwareCategoryEnum] = None
    brand: Optional[str] = None
    model_version: Optional[str] = None
    color: Optional[str] = None
    release_date: Optional[date] = None
    official_price: Optional[str] = None
    specs: Optional[str] = None
    summary: Optional[str] = None
    cover_url: Optional[str] = None
    banner_url: Optional[str] = None
    photos: Optional[str] = None
    source: Optional[str] = None
    source_id: Optional[str] = None

class HardwareRead(HardwareBase):
    id: int
    cover_local_path: Optional[str] = None
    banner_local_path: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    is_deleted: int = 0
    assets: List[HardwareAssetRead] = []

    class Config:
        from_attributes = True

# 硬件统计 Schema
class HardwareStats(BaseModel):
    total_hardware_types: int = 0
    total_asset_count: int = 0
    total_investment_cny: float = 0.0
    active_count: int = 0
    idle_count: int = 0
    collected_count: int = 0
    repairing_count: int = 0
    sold_count: int = 0
    by_category: dict = {}
