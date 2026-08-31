from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
from app.common.enums import (
    PlatformEnum,
    MediaTypeEnum,
    RegionEnum,
    CurrencyEnum,
    SourceEnum,
)
from app.common.consts import (
    DEFAULT_STATUS,
    DEFAULT_PURCHASE_CHANNEL,
    DEFAULT_ENTRY_TYPE,
    DEFAULT_SOURCE,
)


class ScrapedGameItem(BaseModel):
    model_config = ConfigDict(title="游戏刮削候选")

    source: Optional[str] = Field(default=SourceEnum.IGDB.value, description="资料来源，如 IGDB / RAWG / STEAM")
    source_id: Optional[str] = Field(None, description="来源侧游戏 ID")
    igdb_id: Optional[int] = Field(None, description="IGDB 数字 ID")
    title: str = Field(..., description="游戏名称")
    original_title: Optional[str] = Field(None, description="官方原名 / 英文名")
    summary: Optional[str] = Field(None, description="剧情简介")
    cover_url: Optional[str] = Field(None, description="封面图远程地址")
    banner_url: Optional[str] = Field(None, description="横幅图远程地址")
    release_date: Optional[date] = Field(None, description="发售日期")
    developer: Optional[str] = Field(None, description="开发商")
    publisher: Optional[str] = Field(None, description="发行商")
    genres: Optional[str] = Field(None, description="类型标签")
    platforms: List[str] = Field(default_factory=list, description="候选平台列表")
    critic_rating: Optional[float] = Field(None, description="媒体评分")
    director: Optional[str] = Field(None, description="制作人 / 导演")
    protagonist: Optional[str] = Field(None, description="主角")
    franchise: Optional[str] = Field(None, description="所属系列")
    story_duration: Optional[str] = Field(None, description="主线时长")
    completion_duration: Optional[str] = Field(None, description="全收集时长")
    age_rating: Optional[str] = Field(None, description="年龄分级")
    official_price: Optional[str] = Field(None, description="官方指导价原文")
    screenshots: Optional[str] = Field(None, description="剧照 URL 列表（JSON 字符串）")


class CollectionBase(BaseModel):
    model_config = ConfigDict(title="藏品基础字段")

    platform: PlatformEnum = Field(..., description="所属平台，如 PlayStation 5、Nintendo Switch")
    media_type: MediaTypeEnum = Field(..., description="介质版本：实体光盘、实体卡带、数字版等")
    region: RegionEnum = Field(..., description="发行区服：港区、日区、国行等")
    reference_price: float = Field(default=0.0, ge=0.0, description="参考价格（不代表实际入手价）")
    purchase_platform: Optional[str] = Field(default=DEFAULT_PURCHASE_CHANNEL, description="入手平台 / 渠道")
    purchase_currency: CurrencyEnum = Field(default=CurrencyEnum.CNY, description="交易币种")
    purchase_date: Optional[date] = Field(None, description="入手日期")
    status: Optional[str] = Field(default=DEFAULT_STATUS, description="游玩状态")
    play_hours: Optional[float] = Field(default=0.0, ge=0.0, description="游玩时长（小时）")
    storage_box: Optional[str] = Field(None, description="收纳盒位")
    notes: Optional[str] = Field(None, description="备忘录")
    entry_type: Optional[str] = Field(default=DEFAULT_ENTRY_TYPE, description="入库方式：manual 手工，sync 平台同步")


class CollectionCreate(CollectionBase):
    model_config = ConfigDict(title="新增藏品入参")


class CollectionUpdate(BaseModel):
    model_config = ConfigDict(title="更新藏品入参")

    platform: Optional[PlatformEnum] = Field(None, description="所属平台")
    media_type: Optional[MediaTypeEnum] = Field(None, description="介质版本")
    region: Optional[RegionEnum] = Field(None, description="发行区服")
    reference_price: Optional[float] = Field(None, description="参考价格")
    purchase_currency: Optional[CurrencyEnum] = Field(None, description="交易币种")
    purchase_platform: Optional[str] = Field(None, description="入手平台 / 渠道")
    purchase_date: Optional[date] = Field(None, description="入手日期")
    status: Optional[str] = Field(None, description="游玩状态")
    play_hours: Optional[float] = Field(None, description="游玩时长（小时）")
    storage_box: Optional[str] = Field(None, description="收纳盒位")
    notes: Optional[str] = Field(None, description="备忘录")
    entry_type: Optional[str] = Field(None, description="入库方式")


class CollectionOut(CollectionBase):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True, title="藏品详情")

    id: int = Field(..., description="藏品主键")
    game_id: int = Field(..., description="关联游戏 ID（兼容字段，等同 game_repo_id）")
    game_repo_id: int = Field(..., description="关联游戏主档 ID")
    sync_external_id: Optional[str] = Field(None, description="平台同步外部 ID")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    is_deleted: int = Field(default=0, description="软删除标记：0 有效，1 已删除")


class GameCreate(BaseModel):
    model_config = ConfigDict(title="录入游戏入参")

    title: str = Field(..., min_length=1, description="游戏名称")
    source: Optional[str] = Field(default=DEFAULT_SOURCE, description="资料来源")
    source_id: Optional[str] = Field(None, description="来源侧游戏 ID")
    igdb_id: Optional[int] = Field(None, description="IGDB 数字 ID")
    original_title: Optional[str] = Field(None, description="官方原名 / 英文名，首次入库写入后不可修改")
    summary: Optional[str] = Field(None, description="剧情简介")
    cover_url: Optional[str] = Field(None, description="封面图远程地址")
    banner_url: Optional[str] = Field(None, description="横幅图远程地址")
    release_date: Optional[date] = Field(None, description="发售日期")
    developer: Optional[str] = Field(None, description="开发商")
    publisher: Optional[str] = Field(None, description="发行商")
    genres: Optional[str] = Field(None, description="类型标签")
    critic_rating: Optional[float] = Field(None, description="媒体评分")
    director: Optional[str] = Field(None, description="制作人 / 导演")
    protagonist: Optional[str] = Field(None, description="主角")
    franchise: Optional[str] = Field(None, description="所属系列")
    story_duration: Optional[str] = Field(None, description="主线时长")
    completion_duration: Optional[str] = Field(None, description="全收集时长")
    age_rating: Optional[str] = Field(None, description="年龄分级")
    official_price: Optional[str] = Field(None, description="官方指导价原文")
    screenshots: Optional[str] = Field(None, description="剧照 URL 列表（JSON 字符串）")
    collection: CollectionCreate = Field(..., description="绑定的个人藏品条目")


class GameUpdate(BaseModel):
    model_config = ConfigDict(title="更新游戏入参")

    title: Optional[str] = Field(None, min_length=1, max_length=255, description="显示标题（可手动修改）")
    source: Optional[str] = Field(None, description="资料来源")
    source_id: Optional[str] = Field(None, description="来源侧游戏 ID")
    summary: Optional[str] = Field(None, description="剧情简介")
    cover_url: Optional[str] = Field(None, description="封面图远程地址")
    banner_url: Optional[str] = Field(None, description="横幅图远程地址")
    release_date: Optional[date] = Field(None, description="发售日期")
    developer: Optional[str] = Field(None, description="开发商")
    publisher: Optional[str] = Field(None, description="发行商")
    genres: Optional[str] = Field(None, description="类型标签")
    critic_rating: Optional[float] = Field(None, description="媒体评分")
    director: Optional[str] = Field(None, description="制作人 / 导演")
    protagonist: Optional[str] = Field(None, description="主角")
    franchise: Optional[str] = Field(None, description="所属系列")
    story_duration: Optional[str] = Field(None, description="主线时长")
    completion_duration: Optional[str] = Field(None, description="全收集时长")
    age_rating: Optional[str] = Field(None, description="年龄分级")
    official_price: Optional[str] = Field(None, description="官方指导价原文")
    screenshots: Optional[str] = Field(None, description="剧照 URL 列表（JSON 字符串）")


class GameOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True, title="游戏详情")

    id: int = Field(..., description="游戏主档主键")
    source: Optional[str] = Field(default=DEFAULT_SOURCE, description="资料来源")
    source_id: Optional[str] = Field(None, description="来源侧游戏 ID")
    igdb_id: Optional[int] = Field(None, description="IGDB 数字 ID")
    title: str = Field(..., description="游戏名称")
    original_title: Optional[str] = Field(None, description="官方原名 / 英文名")
    summary: Optional[str] = Field(None, description="剧情简介")
    cover_url: Optional[str] = Field(None, description="封面图远程地址")
    banner_url: Optional[str] = Field(None, description="横幅图远程地址")
    cover_local_path: Optional[str] = Field(None, description="封面本地缓存路径")
    banner_local_path: Optional[str] = Field(None, description="横幅本地缓存路径")
    release_date: Optional[date] = Field(None, description="发售日期")
    developer: Optional[str] = Field(None, description="开发商")
    publisher: Optional[str] = Field(None, description="发行商")
    genres: Optional[str] = Field(None, description="类型标签")
    critic_rating: Optional[float] = Field(None, description="媒体评分")
    director: Optional[str] = Field(None, description="制作人 / 导演")
    protagonist: Optional[str] = Field(None, description="主角")
    franchise: Optional[str] = Field(None, description="所属系列")
    story_duration: Optional[str] = Field(None, description="主线时长")
    completion_duration: Optional[str] = Field(None, description="全收集时长")
    age_rating: Optional[str] = Field(None, description="年龄分级")
    official_price: Optional[str] = Field(None, description="官方指导价原文")
    screenshots: Optional[str] = Field(None, description="剧照 URL 列表（JSON 字符串）")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: Optional[datetime] = Field(None, description="更新时间")
    is_deleted: int = Field(default=0, description="软删除标记：0 有效，1 已删除")
    collections: List[CollectionOut] = Field(default_factory=list, description="个人藏品版本列表")


class GameDetailOut(GameOut):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True, title="游戏详情（含其他平台）")

    platform: Optional[str] = Field(
        default=None,
        description="当前详情对应的侧栏筛选平台（PSN / Switch / Steam / Xbox / Epic），空表示全部游戏",
    )
    other_platform_games: List[GameOut] = Field(
        default_factory=list,
        description="同标题的其他平台游戏主档（只读关联展示，不参与合并或写入）",
    )


class DashboardStatsOut(BaseModel):
    model_config = ConfigDict(title="资产看板统计")

    global_total_games: int = Field(default=0, description="全库独立游戏款数")
    global_total_collections: int = Field(default=0, description="全库藏品条目数")
    physical_count: int = Field(default=0, description="实体版藏品数")
    digital_count: int = Field(default=0, description="数字版藏品数")
    total_games: int = Field(default=0, description="游戏款数（兼容字段，等同 global_total_games）")
    global_total_cost_cny: float = Field(default=0.0, description="全局参考总值（游戏 + 硬件，CNY）")
    global_game_cost_cny: float = Field(default=0.0, description="全局游戏参考价值（CNY）")
    global_hardware_cost_cny: float = Field(default=0.0, description="全局硬件入手价值（CNY）")
    total_cost_cny: float = Field(..., description="全景参考总值（等同 global_total_cost_cny）")
    game_cost_cny: float = Field(default=0.0, description="游戏参考价值兼容字段")
    hardware_cost_cny: float = Field(default=0.0, description="硬件参考价值兼容字段")
    total_hardware_count: int = Field(default=0, description="硬件设备款数")
    total_hardware_assets: int = Field(default=0, description="硬件资产条目数")
    total_play_hours: float = Field(default=0.0, description="全库游玩时长合计（小时）")
    hardware_status_distribution: dict[str, int] = Field(default_factory=dict, description="硬件服役状态分布")
    hardware_active_count: int = Field(default=0, description="主力服役中数量")
    hardware_idle_count: int = Field(default=0, description="闲置备用数量")
    hardware_collected_count: int = Field(default=0, description="收藏封箱数量")
    hardware_repairing_count: int = Field(default=0, description="故障保修数量")
    hardware_sold_count: int = Field(default=0, description="已转手数量")
    platform_distribution: dict[str, int] = Field(default_factory=dict, description="各平台独立游戏数量")
    media_distribution: dict[str, int] = Field(default_factory=dict, description="各介质藏品数量")


class PaginatedGamesOut(BaseModel):
    model_config = ConfigDict(title="游戏列表分页")

    items: List[GameOut] = Field(..., description="当前页游戏列表")
    total: int = Field(..., description="符合条件的总条数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页条数")
    total_pages: int = Field(..., description="总页数")


class GamePlatformCountsOut(BaseModel):
    model_config = ConfigDict(title="平台数量")

    platforms: dict[str, int] = Field(default_factory=dict, description="各平台独立游戏数量")
    total: int = Field(default=0, description="全库独立游戏款数")
