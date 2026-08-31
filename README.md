# 🎮 Game Library - 个人全平台游戏与硬件资产海报墙

专为多平台主机玩家与数字藏家打造的游戏与硬件资产管理系统。以海报墙为核心浏览体验，前后端一体化极简架构，无需繁琐的前端 Node.js 构建步骤，开箱即用。

---

## ✨ 核心特性

- **🎬 沉浸式游戏海报墙**：
  - 桌面 Web 布局：左侧平台侧栏 + 海报墙、详情横幅与资产看板。
  - 支持按平台（PS5、PS4、Switch、Switch 2、Xbox、Steam、Epic 等）、介质（实体光盘/卡带、数字版）、通关状态、游玩状态等维度多重筛选。

- **📺 硬件设备与资产管理（Hardware Vault）**：
  - 支持游戏主机、掌机、手柄、VR 设备、游戏外设等硬件设备的全生命周期管理。
  - 支持硬件网络刮削与手动录入，自动缓存封面与横幅背景。
  - **多版本/单品资产管理**：支持记录每个硬件资产的成色、SN 序列号、入手渠道、价格/币种、入手日期、摆放位置与服役状态。
  - **详情页优化排版**：常规信息一行 2 个字段对齐，核心规格与简介等长内容整行通栏展示，支持卡片原位极速编辑与保存。

- **🔄 五大平台云端资产增量同步**：
  - **Steam**：支持个人游戏库及官方标准指导价自动对账。
  - **PlayStation (PSN)**：支持奖杯、数字库与各区服标准版价格同步。
  - **Nintendo Switch**：支持游玩记录、Switch 1 & Switch 2 跨世代识别及别名检索。
  - **Xbox**：支持 Xbox Live 账号游戏库及游玩历史同步。
  - **Epic Games**：支持 Epic 游戏库增量同步。
  - **对账安全保障**：同步仅影响对应平台的自动同步数字版，绝不覆盖或误删实体收藏、硬件及手工录入记录。

- **💰 全平台资产总值看板（Asset Stats）**：
  - 全平台游戏与硬件资产参考总值（CNY）实时汇总。
  - 自动支持多币种（CNY / HKD / JPY / USD / GBP / EUR）智能汇率折算与官方指导价回填。
  - 各平台账号参考价值、总游玩时长、实体/数字版比例多维可视化统计。

---

## 📂 工程结构

```text
game_library/
├── app/                      # Python 核心业务 (FastAPI + SQLAlchemy)
│   ├── api/                  # 接口路由（common / scrape / games / hardware / steam / sync / stats）
│   ├── core/                 # 核心配置 & MySQL 数据库连接
│   ├── models/               # 数据库模型 (GameRepo, GameUserRepo, GameHardware, GameUserHardware)
│   ├── schemas/              # Pydantic 数据验证模型
│   ├── services/             # 刮削器、多平台同步器、汇率估值与图片本地缓存服务
│   └── main.py               # FastAPI 服务入口
├── sql/
│   └── schema.sql            # 创建数据库与四张核心表（可重复执行）
├── static/                   # 静态资源与前端单页应用
│   ├── index.html            # SPA 壳（模板 + 路由容器）
│   ├── css/
│   │   ├── tailwind.min.css  # 预编译 Tailwind
│   │   └── app.css           # 项目自定义样式
│   ├── js/
│   │   ├── main.js           # 入口：挂载 Vue 应用
│   │   ├── lib/              # 工具模块（api / cache / catalog / constants）
│   │   ├── composables/      # 编排层 + 通用 UI（toast / ui-shell / core）
│   │   └── views/            # 各视图业务模块（platform-sync / hardware / games / router）
│   ├── games/                # 运行时游戏媒体缓存（按平台/游戏/covers|banners|screenshots 分层）
│   └── hardware/             # 运行时硬件图片缓存（按设备/covers|banners|screenshots 分层）
├── storage/                  # 平台会话与 Epic legendary 缓存目录
├── tests/                    # 单元测试与回归测试集
├── requirements.txt          # Python 依赖清单
├── .env.example              # 环境变量配置模板
├── start-local.sh            # 本地 Python 开发启动（热重载）
├── start.sh                  # Docker Compose 一键部署启动
├── Dockerfile                # Docker 镜像构建文件
├── docker-compose.yml        # Docker Compose 一键部署配置（含 MySQL）
└── README.md
```

---

## 🚀 快速启动

### 方式一：本地 Python 运行

```bash
cd game_library

# 1. 安装依赖
pip install -r requirements.txt

# 2. 复制并编辑配置文件
cp .env.example .env
# 编辑 .env，配置 MySQL、IGDB 与代理；平台同步在应用内授权

# 3. 初始化 MySQL 数据库与表结构（需本机已安装并可连接 MySQL）
mysql -u root -p --default-character-set=utf8mb4 < sql/schema.sql

# 4. 启动服务（启动时会再次校验连接，并按模型补齐缺失的表）
./start-local.sh
# 等价于: uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

> `start-local.sh` 会自动补齐 `.env`（若不存在）、创建 `storage` / 媒体缓存目录，并在缺少依赖时安装 `requirements.txt`。端口写在 `.env` 的 `GAME_LIBRARY_PORT`，也可用 `GAME_LIBRARY_PORT=9000 ./start-local.sh` 临时覆盖。

- Web 前端界面：[http://localhost:8080](http://localhost:8080)
- Scalar 接口文档：[http://localhost:8080/docs](http://localhost:8080/docs)
- OpenAPI JSON：[http://localhost:8080/openapi.json](http://localhost:8080/openapi.json)

> **首次使用**：仓库不再附带预置游戏/硬件数据。建库后库表为空，请通过 Web 界面手动录入、IGDB 刮削搜索，或在「平台同步」页完成 Steam / PSN / Xbox / Nintendo / Epic 授权后拉取数字库。

---

### 方式二：Docker / NAS (群晖 / 极空间 / 绿联 / 飞牛) 部署

1. 准备配置文件：
```bash
cd game_library
cp .env.example .env
# 编辑 .env，配置 MySQL、IGDB 与代理；平台同步在应用内授权
```

2. 启动容器：
```bash
./start.sh
# 等价于: docker compose up -d --build
# 指定端口: GAME_LIBRARY_PORT=9000 ./start.sh
# 跳过重建: BUILD=0 ./start.sh
```

3. 常用管理命令：
```bash
# 查看运行日志
docker compose logs -f game-library

# 停止服务
docker compose down

# 指定端口启动（例如宿主机 9000 端口）
GAME_LIBRARY_PORT=9000 docker compose up -d
```

> **数据持久化说明**：MySQL 数据保存在 Docker volume `mysql_data`（**仅首次**初始化空数据卷时会自动执行 `sql/schema.sql` 建库建表；已有数据的 volume 不会重复执行）；平台授权会话保存在 `./storage/sync_session.json`，Epic Legendary 缓存在 `./storage/epic/`，刮削下载的图片保存在 `./static/games/` 与 `./static/hardware/`（按平台/游戏或设备分层）。容器升级或重启后这些数据不会丢失。若使用外部已有 MySQL，请自行执行 `sql/schema.sql`，并在 `.env` 中填写连接信息；同时可去掉 compose 中的 `mysql` 服务与 `MYSQL_HOST: mysql` 覆盖。

---

## ⚙️ 环境变量配置说明

参考 `.env.example`，主要配置项如下：

| 配置项 | 说明 | 必填 |
| :--- | :--- | :---: |
| `MYSQL_HOST` | MySQL 主机地址（本地默认 `127.0.0.1`，Compose 内会覆盖为 `mysql`） | 是 |
| `MYSQL_PORT` | MySQL 端口（默认 `3306`） | 是 |
| `MYSQL_USER` | MySQL 用户名 | 是 |
| `MYSQL_PASSWORD` | MySQL 密码 | 是 |
| `MYSQL_DATABASE` | 数据库名（默认 `game_library`） | 是 |
| `MYSQL_ROOT_PASSWORD` | Compose 内置 MySQL 的 root 密码 | 仅 Docker 内置 MySQL 时需要 |
| `DATABASE_URL` | 可选，整串覆盖上面的拆分配置（如 `mysql+asyncmy://user:pass@host:3306/game_library?charset=utf8mb4`） | 否 |
| `TWITCH_CLIENT_ID` | Twitch 开发者 Client ID（用于 IGDB 游戏元数据刮削） | 是（若需刮削） |
| `TWITCH_CLIENT_SECRET` | Twitch 开发者 Client Secret | 是（若需刮削） |
| `PROXY_URL` | HTTP/HTTPS 网络代理地址（如 `http://127.0.0.1:7890`），供 Steam / PSN / Xbox / Nintendo / Epic / IGDB 访问 | 否 |
| `SYNC_CONCURRENCY` | 每个平台同步任务内的并发请求数（默认 `5`，有效范围 1–20）。多平台可同时同步，各自独立占用该配额，互不抢占 | 否 |
| `GAME_LIBRARY_PORT` | Web 前端 / 接口端口（默认 `8080`）。本地为监听端口，Docker 为宿主机映射端口 | 否 |
| `BACKEND_CORS_ORIGINS` | 跨域白名单（默认 `["*"]`） | 否 |

平台账号（Steam / PSN / Xbox / Nintendo / Epic）**不要**写入 `.env`，请在 Web 界面「平台同步」页完成授权；凭据持久化到 `storage/sync_session.json`。首次启动时，若存在旧版 `.env` 平台字段或 `storage/*_session.json`，会自动迁移到 `sync_session.json`。

---

## 🗄️ 数据库说明

`sql/schema.sql` 创建 `game_library` 库及四张核心表：

| 表名 | 用途 |
| :--- | :--- |
| `game_repo` | 公共游戏档案（标题、元数据、封面等） |
| `game_user_repo` | 个人游戏藏品与游玩记录（平台、介质、价格、同步对账 ID 等） |
| `game_hardware` | 公共硬件设备档案 |
| `game_user_hardware` | 个人硬件单品资产（成色、SN、入手价等） |

除手动执行 `schema.sql` 外，应用启动时还会通过 SQLAlchemy `create_all` 补齐缺失表结构，便于本地快速试跑；生产环境仍建议以 `schema.sql` 为准，以保留完整索引与约束定义。

---

## 🛡️ 同步安全与重置管理

- **增量对账**：Steam、Epic、PlayStation、Xbox 同步以「平台 + 平台外部游戏 ID」唯一绑定，同名游戏跨平台独立归档。
- **故障保护**：远端接口异常、网络超时或获取列表为空时，自动跳过删除对账，绝不误删本地藏品；封面下载失败亦保留现有图像。

---

## 🧪 测试与质量保障

```bash
# 执行完整单元测试集
python -m unittest discover -s tests -v

# 检查 Python 语法与模块编译
python -m compileall -q app
```

