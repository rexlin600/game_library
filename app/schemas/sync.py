from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

from app.common.enums import SyncPlatformEnum


class SyncBoardCard(BaseModel):
    model_config = ConfigDict(title="同步授权看板卡")

    platform: str = Field(..., description="平台码：STEAM / EPIC / PSN / XBOX / NINTENDO")
    has_env_key: bool = Field(..., description="是否已具备可同步的会话（来自 sync_session.json）")
    ready: bool = Field(..., description="是否已就绪、可立即同步")
    env_var_name: str = Field(..., description="凭据说明（人类可读，非环境变量名）")
    account: Optional[dict[str, Any]] = Field(None, description="已绑定账号卡片；未绑定时为 null")
    session_error: Optional[str] = Field(None, description="会话或凭据异常说明")
    sync_state: dict[str, Any] = Field(default_factory=dict, description="当前同步任务进度")


class SyncBoardListOut(BaseModel):
    model_config = ConfigDict(title="同步授权看板列表")

    items: list[SyncBoardCard] = Field(..., description="看板卡片列表")


class SteamAuthorizeIn(BaseModel):
    model_config = ConfigDict(title="Steam 账号授权入参")

    platform: Literal["STEAM"] = Field(..., description="平台码")
    steam_id: Optional[str] = Field(None, description="SteamID64 或个人主页链接；缺省则返回 OpenID 地址")
    api_key: Optional[str] = Field(None, description="Steam Web API Key；与 steam_id 一起提交时必填")


class NintendoAuthorizeIn(BaseModel):
    model_config = ConfigDict(title="Nintendo 账号授权入参")

    platform: Literal["NINTENDO"] = Field(..., description="平台码")


class EpicAuthorizeIn(BaseModel):
    model_config = ConfigDict(title="Epic 账号授权入参")

    platform: Literal["EPIC"] = Field(..., description="平台码")


class XboxAuthorizeIn(BaseModel):
    model_config = ConfigDict(title="Xbox 账号授权入参")

    platform: Literal["XBOX"] = Field(..., description="平台码")


class PsnAuthorizeIn(BaseModel):
    model_config = ConfigDict(title="PlayStation 账号授权入参")

    platform: Literal["PSN"] = Field(..., description="平台码")


AuthorizeRequest = Annotated[
    Union[SteamAuthorizeIn, NintendoAuthorizeIn, EpicAuthorizeIn, XboxAuthorizeIn, PsnAuthorizeIn],
    Field(discriminator="platform"),
]


class SteamBindIn(BaseModel):
    model_config = ConfigDict(title="Steam 认证绑定入参（不支持）")

    platform: Literal["STEAM"] = Field(..., description="平台码；Steam 必须走账号授权")


class PsnBindIn(BaseModel):
    model_config = ConfigDict(title="PlayStation 认证绑定入参")

    platform: Literal["PSN"] = Field(..., description="平台码")
    token: str = Field(..., min_length=1, description="64 位 PSN NPSSO Token")


class XboxBindIn(BaseModel):
    model_config = ConfigDict(title="Xbox 认证绑定入参")

    platform: Literal["XBOX"] = Field(..., description="平台码")
    token: str = Field(..., min_length=1, description="OpenXBL API Key")


class EpicBindIn(BaseModel):
    model_config = ConfigDict(title="Epic 认证绑定入参")

    platform: Literal["EPIC"] = Field(..., description="平台码")
    authorization_code: str = Field(..., min_length=1, description="Epic Authorization Code")


class NintendoBindIn(BaseModel):
    model_config = ConfigDict(title="Nintendo 认证绑定入参")

    platform: Literal["NINTENDO"] = Field(..., description="平台码")
    token: str = Field(..., min_length=1, description="Session Token 或授权回调 URL")
    session_id: Optional[str] = Field(None, description="生成授权链接时返回的会话 ID")


BindRequest = Annotated[
    Union[SteamBindIn, PsnBindIn, XboxBindIn, EpicBindIn, NintendoBindIn],
    Field(discriminator="platform"),
]


class SyncRunIn(BaseModel):
    model_config = ConfigDict(title="立即同步入参")

    platform: SyncPlatformEnum = Field(..., description="要同步的平台")


class AuthorizePrepareOut(BaseModel):
    model_config = ConfigDict(title="外部授权准备信息")

    auth_url: str = Field(..., description="外部授权或 OpenID 跳转地址")
    session_id: Optional[str] = Field(None, description="Nintendo 授权会话 ID")


class AuthorizeOut(BaseModel):
    model_config = ConfigDict(title="账号授权结果")

    action: Literal["prepare", "bound"] = Field(..., description="prepare=打开外部授权；bound=已写入会话")
    board: Optional[SyncBoardCard] = Field(None, description="绑定成功时的看板卡")
    prepare: Optional[AuthorizePrepareOut] = Field(None, description="需要外部跳转时的准备信息")
