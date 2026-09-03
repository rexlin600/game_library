from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.common.consts import DEFAULT_GUIDE_CATEGORY, DEFAULT_GUIDE_ITEM_TYPE


class GuideItemOut(BaseModel):
    model_config = ConfigDict(title="已录入攻略", from_attributes=True)

    id: int
    item_type: str
    category: str
    source: str
    source_id: str
    title: str
    author: Optional[str] = None
    canonical_url: str
    cover_url: Optional[str] = None
    cover_local_path: Optional[str] = None
    duration_sec: Optional[int] = None
    play_count: int = 0
    like_count: int = 0
    share_count: int = 0
    favorite_count: int = 0
    is_pinned: int = 0
    origin: str = "manual"
    fetched_at: Optional[datetime] = None


class GuideListOut(BaseModel):
    model_config = ConfigDict(title="攻略列表")

    game_id: int
    counts: Dict[str, int] = Field(default_factory=dict)
    categories: Dict[str, int] = Field(default_factory=dict)
    items: List[GuideItemOut] = Field(default_factory=list)


class GuideCandidateOut(BaseModel):
    model_config = ConfigDict(title="攻略搜索候选")

    source: str
    source_id: str
    item_type: str
    suggested_item_type: str
    suggested_category: str
    title: str
    author: Optional[str] = None
    canonical_url: str
    cover_url: Optional[str] = None
    duration_sec: Optional[int] = None
    play_count: int = 0
    like_count: int = 0
    share_count: int = 0
    favorite_count: int = 0
    already_imported: bool = False
    imported_id: Optional[int] = None
    category: str = DEFAULT_GUIDE_CATEGORY


class GuideSearchOut(BaseModel):
    model_config = ConfigDict(title="攻略搜索结果")

    q: str
    items: List[GuideCandidateOut] = Field(default_factory=list)
    warning: Optional[str] = None
    page: int = 1
    page_size: int = 20
    has_more: bool = False


class GuideCreateIn(BaseModel):
    model_config = ConfigDict(title="手动录入攻略")

    canonical_url: HttpUrl
    title: Optional[str] = None
    author: Optional[str] = None
    item_type: str = DEFAULT_GUIDE_ITEM_TYPE
    category: str = DEFAULT_GUIDE_CATEGORY
    cover_url: Optional[str] = None


class GuideImportItemIn(BaseModel):
    model_config = ConfigDict(title="勾选录入项")

    source: str
    source_id: str
    item_type: str = DEFAULT_GUIDE_ITEM_TYPE
    category: str = DEFAULT_GUIDE_CATEGORY
    title: str
    author: Optional[str] = None
    canonical_url: HttpUrl
    cover_url: Optional[str] = None
    duration_sec: Optional[int] = None
    play_count: int = 0
    like_count: int = 0
    share_count: int = 0
    favorite_count: int = 0


class GuideImportIn(BaseModel):
    model_config = ConfigDict(title="批量录入攻略")

    items: List[GuideImportItemIn]


class GuideUpdateIn(BaseModel):
    model_config = ConfigDict(title="更新已录攻略")

    category: Optional[str] = None
    item_type: Optional[str] = None
    is_pinned: Optional[int] = None
    is_hidden: Optional[int] = None
