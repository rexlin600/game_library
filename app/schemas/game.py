from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from app.common.enums import (
    PlatformEnum,
    MediaTypeEnum,
    RegionEnum,
    CurrencyEnum,
    PurchaseChannelEnum,
    PlayStatusEnum
)
from app.common.consts import (
    DEFAULT_PLATFORM,
    DEFAULT_MEDIA_TYPE,
    DEFAULT_REGION,
    DEFAULT_STATUS,
    DEFAULT_CURRENCY,
    DEFAULT_PURCHASE_CHANNEL
)

# --- 刮削候选与详情 Schema ---
class ScrapedGameItem(BaseModel):
    source: Optional[str] = "IGDB"
    source_id: Optional[str] = None
    igdb_id: Optional[int] = None
    title: str
    original_title: Optional[str] = None
    summary: Optional[str] = None
    cover_url: Optional[str] = None
    banner_url: Optional[str] = None
    release_date: Optional[date] = None
    developer: Optional[str] = None
    publisher: Optional[str] = None
    genres: Optional[str] = None
    platforms: List[str] = []
    critic_rating: Optional[float] = None
    
    # 影视级全景扩展字段
    director: Optional[str] = None
    protagonist: Optional[str] = None
    franchise: Optional[str] = None
    story_duration: Optional[str] = None
    completion_duration: Optional[str] = None
    age_rating: Optional[str] = None
    official_price: Optional[str] = None
    screenshots: Optional[str] = None

# --- 用户资产 (GameUserRepo / Collection) ---
class CollectionBase(BaseModel):
    # 必填枚举/常量字段
    platform: PlatformEnum = Field(..., description="所属平台: PS5, PS4, NS, Xbox, Steam 等 (必填枚举)")
    media_type: MediaTypeEnum = Field(..., description="介质版本: 实体光盘, 实体卡带, 数字版 等 (必填枚举)")
    region: RegionEnum = Field(..., description="发行区服: 港区, 日区, 国行 等 (必填枚举)")
    reference_price: float = Field(default=0.0, ge=0.0, description="参考价格 (>=0，不代表实际入手价)")
    purchase_platform: Optional[str] = Field(default="拼多多", description="入手平台/渠道")
    
    # 选填字段
    purchase_currency: CurrencyEnum = Field(default=CurrencyEnum.CNY, description="交易币种: CNY, HKD, JPY, USD (枚举)")
    purchase_date: Optional[date] = None
    status: Optional[str] = Field(default=DEFAULT_STATUS, description="游玩状态")
    play_hours: Optional[float] = Field(default=0.0, ge=0.0, description="游玩时长(小时)")
    storage_box: Optional[str] = Field(None, description="收纳盒位")
    notes: Optional[str] = Field(None, description="备忘录")
    entry_type: Optional[str] = Field(default="manual", description="入库方式: manual(手动录入/选择), sync(平台自动同步/匹配)")

class CollectionCreate(CollectionBase):
    pass

class CollectionUpdate(BaseModel):
    platform: Optional[PlatformEnum] = None
    media_type: Optional[MediaTypeEnum] = None
    region: Optional[RegionEnum] = None
    reference_price: Optional[float] = None
    purchase_currency: Optional[CurrencyEnum] = None
    purchase_platform: Optional[str] = None
    purchase_date: Optional[date] = None
    status: Optional[str] = None
    play_hours: Optional[float] = None
    storage_box: Optional[str] = None
    notes: Optional[str] = None
    entry_type: Optional[str] = None

class CollectionOut(CollectionBase):
    id: int
    game_id: int
    game_repo_id: int
    sync_external_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    is_deleted: int = 0

    class Config:
        from_attributes = True
        use_enum_values = True

# --- 游戏档案元数据 (GameRepo / Game) ---
class GameCreate(BaseModel):
    # 游戏名称 (必填)
    title: str = Field(..., min_length=1, description="游戏名称 (必填)")
    
    # 刮削与公共元数据
    source: Optional[str] = "MANUAL"
    source_id: Optional[str] = None
    igdb_id: Optional[int] = None
    original_title: Optional[str] = None
    summary: Optional[str] = None
    cover_url: Optional[str] = None
    banner_url: Optional[str] = None
    release_date: Optional[date] = None
    developer: Optional[str] = None
    publisher: Optional[str] = None
    genres: Optional[str] = None
    critic_rating: Optional[float] = None
    
    # 影视级全景元数据
    director: Optional[str] = None
    protagonist: Optional[str] = None
    franchise: Optional[str] = None
    story_duration: Optional[str] = None
    completion_duration: Optional[str] = None
    age_rating: Optional[str] = None
    official_price: Optional[str] = None
    screenshots: Optional[str] = None
    
    # 绑定的个人资产条目 (必填)
    collection: CollectionCreate

class GameUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    source: Optional[str] = None
    source_id: Optional[str] = None
    original_title: Optional[str] = None
    summary: Optional[str] = None
    cover_url: Optional[str] = None
    banner_url: Optional[str] = None
    release_date: Optional[date] = None
    developer: Optional[str] = None
    publisher: Optional[str] = None
    genres: Optional[str] = None
    critic_rating: Optional[float] = None
    director: Optional[str] = None
    protagonist: Optional[str] = None
    franchise: Optional[str] = None
    story_duration: Optional[str] = None
    completion_duration: Optional[str] = None
    age_rating: Optional[str] = None
    official_price: Optional[str] = None
    screenshots: Optional[str] = None

class GameOut(BaseModel):
    id: int
    source: Optional[str] = "MANUAL"
    source_id: Optional[str] = None
    igdb_id: Optional[int] = None
    title: str
    original_title: Optional[str] = None
    summary: Optional[str] = None
    cover_url: Optional[str] = None
    banner_url: Optional[str] = None
    cover_local_path: Optional[str] = None
    banner_local_path: Optional[str] = None
    release_date: Optional[date] = None
    developer: Optional[str] = None
    publisher: Optional[str] = None
    genres: Optional[str] = None
    critic_rating: Optional[float] = None
    
    director: Optional[str] = None
    protagonist: Optional[str] = None
    franchise: Optional[str] = None
    story_duration: Optional[str] = None
    completion_duration: Optional[str] = None
    age_rating: Optional[str] = None
    official_price: Optional[str] = None
    screenshots: Optional[str] = None
    
    created_at: datetime
    updated_at: Optional[datetime] = None
    is_deleted: int = 0
    collections: List[CollectionOut] = []

    class Config:
        from_attributes = True
        use_enum_values = True

# --- 看板统计 Schema ---
class DashboardStatsOut(BaseModel):
    global_total_games: int = 0
    global_total_collections: int = 0
    physical_count: int = 0
    digital_count: int = 0
    total_games: int = 0
    global_total_cost_cny: float = 0.0  # 全局总投入 (所有游戏 + 硬件)
    global_game_cost_cny: float = 0.0   # 兼容字段：全局游戏参考总价
    global_hardware_cost_cny: float = 0.0  # 全局硬件总投入
    total_cost_cny: float  # 全景总投入 (等于 global_total_cost_cny)
    game_cost_cny: float = 0.0  # 兼容字段：全局/筛选游戏参考总价
    hardware_cost_cny: float = 0.0  # 硬件设备投入
    total_hardware_count: int = 0  # 硬件设备款数
    total_hardware_assets: int = 0  # 硬件资产条目数
    platform_distribution: dict[str, int] = {}
    media_distribution: dict[str, int] = {}

class PaginatedGamesOut(BaseModel):
    items: List[GameOut]
    total: int
    page: int
    page_size: int
    total_pages: int
