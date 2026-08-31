"""Scalar 与 OpenAPI 文档装配。"""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from scalar_fastapi import AgentScalarConfig, get_scalar_api_reference

DOCS_URL = "/docs"
OPENAPI_URL = "/openapi.json"

OPENAPI_TAGS = [
    {"name": "公共选项", "description": "公共枚举、下拉选项与外链图片代理"},
    {"name": "刮削搜索", "description": "游戏与硬件元数据在线刮削搜索"},
    {"name": "游戏与藏品", "description": "游戏主档、海报墙列表与个人藏品"},
    {"name": "游戏攻略", "description": "游戏攻略元数据搜索候选与勾选录入"},
    {"name": "硬件设备", "description": "硬件设备档案与单品资产管理"},
    {"name": "Steam 库同步", "description": "Steam OpenID 授权与游戏库同步"},
    {"name": "多平台数字同步", "description": "PSN / Xbox / Nintendo / Epic / Steam 数字库同步"},
    {"name": "资产看板", "description": "全平台游戏与硬件资产看板统计"},
]

OPENAPI_DESCRIPTION = """
个人全平台游戏与硬件资产海报墙的 HTTP API 契约。

前后端同进程：Web 单页由根路径提供，业务接口统一挂在 `/api` 下。本页只包含当前进程可调用的 JSON 接口。

### 鉴权

- 无用户登录体系。平台同步凭据来自 `.env` 或页面即时绑定后的服务端会话。

### 统一响应

所有 JSON 接口使用同一信封：

```json
{
  "retCode": 1,
  "msg": "success",
  "data": {},
  "requestId": "xxx"
}
```

- `retCode` 为 `1` 表示成功，其他值表示失败
- HTTP 状态码仍表达传输层结果（400 / 404 / 409 / 422 等）
- 日期字段为 `YYYY-MM-DD`，时间戳为 ISO datetime

### 约定

- 游戏 / 藏品 / 硬件档案均为软删除（`is_deleted=1`），列表接口默认不返回已删记录
- 侧栏数量走独立接口：`GET /api/games/counts`、`GET /api/hardware/counts`。列表只返回当前筛选分页，不含其它平台或分类的数量
- 游戏 `reference_price` 是参考价，不是实付价；硬件 `purchase_price` 是入手价。看板折算为 CNY

### 文档入口

| 入口 | Scalar 文档 | OpenAPI schema |
|---|---|---|
| 本服务 | `/docs` | `/openapi.json` |
""".strip()


def _scalar_html(request: Request) -> HTMLResponse:
    return get_scalar_api_reference(
        openapi_url=OPENAPI_URL,
        title=request.app.title,
        agent=AgentScalarConfig(disabled=True),
    )


def build_docs_router() -> APIRouter:
    router = APIRouter()

    @router.get(DOCS_URL, include_in_schema=False)
    async def scalar_docs(request: Request) -> HTMLResponse:
        return _scalar_html(request)

    return router


docs_router = build_docs_router()
