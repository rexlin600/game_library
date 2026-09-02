from datetime import date, datetime
from typing import Any, Optional, List
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.common.enums import (
    HardwareCategoryEnum,
    HardwareStatusEnum,
    HardwareConditionEnum,
    CurrencyEnum,
)
from app.common.consts import DEFAULT_HARDWARE_PURCHASE_CHANNEL, DEFAULT_SOURCE


def _coerce_blank_strings(data: Any) -> Any:
    """把空字符串当成未填写，避免 date / enum 等字段被 '' 打成 422。"""
    if not isinstance(data, dict):
        return data
    return {
        key: (None if isinstance(value, str) and not value.strip() else value)
        for key, value in data.items()
    }


class ScrapedHardwareItem(BaseModel):
    model_config = ConfigDict(title="硬件刮削候选")

    name: str = Field(..., description="设备名称")
    original_name: Optional[str] = Field(None, description="官方英文 / 原名")
    category: HardwareCategoryEnum = Field(default=HardwareCategoryEnum.CONSOLE, description="设备分类")
    brand: str = Field(default="Sony", description="制造厂商 / 品牌")
    model_version: Optional[str] = Field(None, description="具体型号版本")
    color: Optional[str] = Field(None, description="外观颜色")
    release_date: Optional[date] = Field(None, description="发售日期")
    official_price: Optional[str] = Field(None, description="官方指导价原文")
    specs: Optional[str] = Field(None, description="核心规格")
    summary: Optional[str] = Field(None, description="设备简介")
    cover_url: Optional[str] = Field(None, description="封面图远程地址")
    banner_url: Optional[str] = Field(None, description="横幅图远程地址")
    photos: Optional[str] = Field(None, description="实拍图 URL 列表（JSON 字符串）")
    source: Optional[str] = Field(default=DEFAULT_SOURCE, description="资料来源")
    source_id: Optional[str] = Field(None, description="来源侧设备 ID")


class HardwareAssetBase(BaseModel):
    model_config = ConfigDict(title="硬件资产基础字段")

    @model_validator(mode="before")
    @classmethod
    def coerce_blank_strings(cls, data: Any) -> Any:
        return _coerce_blank_strings(data)

    condition: HardwareConditionEnum = Field(default=HardwareConditionEnum.BRAND_NEW, description="成色")
    purchase_price: float = Field(default=0.0, ge=0.0, description="入手价格")
    purchase_currency: CurrencyEnum = Field(default=CurrencyEnum.CNY, description="币种")
    purchase_platform: str = Field(default=DEFAULT_HARDWARE_PURCHASE_CHANNEL, min_length=1, description="入手渠道")
    purchase_date: Optional[date] = Field(None, description="入手日期")
    serial_number: Optional[str] = Field(None, description="SN 序列号")
    status: HardwareStatusEnum = Field(default=HardwareStatusEnum.ACTIVE, description="服役状态")
    storage_location: Optional[str] = Field(None, description="收纳 / 摆放位置")
    notes: Optional[str] = Field(None, description="体验评语 / 备忘")

    @field_validator("purchase_platform", mode="before")
    @classmethod
    def normalize_purchase_platform(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return DEFAULT_HARDWARE_PURCHASE_CHANNEL
        return value


class HardwareAssetCreate(HardwareAssetBase):
    model_config = ConfigDict(title="新增硬件资产入参")


class HardwareAssetUpdate(BaseModel):
    model_config = ConfigDict(title="更新硬件资产入参")

    @model_validator(mode="before")
    @classmethod
    def coerce_blank_strings(cls, data: Any) -> Any:
        return _coerce_blank_strings(data)

    condition: Optional[HardwareConditionEnum] = Field(None, description="成色")
    purchase_price: Optional[float] = Field(None, ge=0.0, description="入手价格")
    purchase_currency: Optional[CurrencyEnum] = Field(None, description="币种")
    purchase_platform: Optional[str] = Field(None, description="入手渠道")
    purchase_date: Optional[date] = Field(None, description="入手日期")
    serial_number: Optional[str] = Field(None, description="SN 序列号")
    status: Optional[HardwareStatusEnum] = Field(None, description="服役状态")
    storage_location: Optional[str] = Field(None, description="收纳 / 摆放位置")
    notes: Optional[str] = Field(None, description="体验评语 / 备忘")


class HardwareAssetRead(HardwareAssetBase):
    model_config = ConfigDict(from_attributes=True, title="硬件资产详情")

    id: int = Field(..., description="资产主键")
    hardware_id: int = Field(..., description="关联硬件档案 ID")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    is_deleted: int = Field(default=0, description="软删除标记：0 有效，1 已删除")


class HardwareBase(BaseModel):
    model_config = ConfigDict(title="硬件档案基础字段")

    name: str = Field(..., min_length=1, max_length=255, description="设备名称")
    original_name: Optional[str] = Field(None, max_length=255, description="官方英文 / 原名，首次入库写入后不可修改")
    category: HardwareCategoryEnum = Field(default=HardwareCategoryEnum.CONSOLE, description="设备分类")
    brand: str = Field(default="Sony", min_length=1, max_length=100, description="制造厂商 / 品牌")
    model_version: Optional[str] = Field(None, max_length=100, description="具体型号版本")
    color: Optional[str] = Field(None, max_length=50, description="外观颜色")
    release_date: Optional[date] = Field(None, description="发售日期")
    official_price: Optional[str] = Field(None, description="官方指导价原文")
    specs: Optional[str] = Field(None, description="核心规格")
    summary: Optional[str] = Field(None, description="设备简介")
    cover_url: Optional[str] = Field(None, description="封面图远程地址")
    banner_url: Optional[str] = Field(None, description="横幅图远程地址")
    photos: Optional[str] = Field(None, description="实拍图 URL 列表（JSON 字符串）")
    source: Optional[str] = Field(default=DEFAULT_SOURCE, description="资料来源")
    source_id: Optional[str] = Field(None, description="来源侧设备 ID")


class HardwareCreate(HardwareBase):
    model_config = ConfigDict(title="录入硬件入参")

    asset: HardwareAssetCreate = Field(..., description="绑定的个人资产条目")


class HardwareUpdate(BaseModel):
    model_config = ConfigDict(title="更新硬件档案入参")

    name: Optional[str] = Field(None, description="设备显示名称（可手动修改）")
    category: Optional[HardwareCategoryEnum] = Field(None, description="设备分类")
    brand: Optional[str] = Field(None, description="制造厂商 / 品牌")
    model_version: Optional[str] = Field(None, description="具体型号版本")
    color: Optional[str] = Field(None, description="外观颜色")
    release_date: Optional[date] = Field(None, description="发售日期")
    official_price: Optional[str] = Field(None, description="官方指导价原文")
    specs: Optional[str] = Field(None, description="核心规格")
    summary: Optional[str] = Field(None, description="设备简介")
    cover_url: Optional[str] = Field(None, description="封面图远程地址")
    banner_url: Optional[str] = Field(None, description="横幅图远程地址")
    photos: Optional[str] = Field(None, description="实拍图 URL 列表（JSON 字符串）")
    source: Optional[str] = Field(None, description="资料来源")
    source_id: Optional[str] = Field(None, description="来源侧设备 ID")


class HardwareRead(HardwareBase):
    model_config = ConfigDict(from_attributes=True, title="硬件设备详情")

    id: int = Field(..., description="硬件档案主键")
    cover_local_path: Optional[str] = Field(None, description="封面本地缓存路径")
    banner_local_path: Optional[str] = Field(None, description="横幅本地缓存路径")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    is_deleted: int = Field(default=0, description="软删除标记：0 有效，1 已删除")
    assets: List[HardwareAssetRead] = Field(default_factory=list, description="个人资产条目列表")


class HardwareListOut(BaseModel):
    model_config = ConfigDict(title="硬件设备列表")

    items: List[HardwareRead] = Field(default_factory=list, description="硬件设备列表")
    total: int = Field(..., description="当前筛选结果总条数")
    page: int = Field(..., description="当前页码，从1开始")
    page_size: int = Field(..., description="每页条数")
    total_pages: int = Field(..., description="筛选结果总页数")


class HardwareCountsOut(BaseModel):
    model_config = ConfigDict(title="硬件数量")

    total: int = Field(..., description="硬件设备款数")
