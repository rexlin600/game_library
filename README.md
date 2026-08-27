# 🎮 Game Library - 个人全平台游戏与硬件资产媒体库

专为多平台主机玩家与数字藏家打造的影视 NAS 风格（Plex / Emby / Jellyfin 体验）单体游戏与硬件资产管理系统。前后端一体化极简架构，无需繁琐的前端 Node.js 构建步骤，开箱即用。

---

## ✨ 核心特性

- **🎬 影视 NAS 沉浸式海报墙**：
  - 响应式设计，完美适配 PC、iPad 与手机移动端。
  - 支持按平台（PS5、PS4、Switch、Switch 2、Xbox、Steam、Epic 等）、介质（实体光盘/卡带、数字版）、通关状态、游玩状态等维度多重筛选。
  - 移动端原生级体验：支持下拉释放刷新、侧滑边缘返回、PWA 主屏幕独立 App 体验。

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
│   ├── api/                  # 接口路由 (scrape 刮削, games 资产, hardware 硬件, sync 同步, stats 看板)
│   ├── core/                 # 核心配置 & SQLite 数据库连接
│   ├── models/               # 数据库模型 (Game, UserCollection, Hardware, HardwareAsset)
│   ├── schemas/              # Pydantic 数据验证模型
│   ├── services/             # 刮削器、多平台同步器、汇率估值与图片本地缓存服务
│   └── main.py               # FastAPI 服务入口
├── static/                   # 静态资源与前端单页应用
│   ├── index.html            # 影视 NAS 响应式海报墙 (Vue 3 + Tailwind + Lucide Icons)
│   ├── manifest.json         # PWA 主屏幕安装清单
│   ├── sw.js                 # 离线缓存 Service Worker
│   ├── covers/               # 运行时游戏海报缓存
│   ├── banners/              # 运行时游戏横幅背景缓存
│   ├── screenshots/          # 运行时游戏截图缓存
│   └── hardware/             # 运行时硬件图片缓存
├── storage/                  # 本地 SQLite 数据库目录 (game_vault.db)
├── tests/                    # 单元测试与回归测试集
├── requirements.txt          # Python 依赖清单
├── .env.example              # 环境变量配置模板
├── Dockerfile                # Docker 镜像构建文件
├── docker-compose.yml        # Docker Compose 一键部署配置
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
# 编辑 .env，配置 IGDB (Twitch API) 及需要同步的各平台凭据

# 3. 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- Web 前端界面：[http://localhost:8000](http://localhost:8000)
- OpenAPI 交互式接口文档：[http://localhost:8000/api/docs](http://localhost:8000/api/docs)

---

### 方式二：Docker / NAS (群晖 / 极空间 / 绿联 / 飞牛) 部署

1. 准备配置文件：
```bash
cd game_library
cp .env.example .env
# 编辑 .env 配置相关 API 凭据
```

2. 启动容器：
```bash
docker compose up -d --build
```

3. 常用管理命令：
```bash
# 查看运行日志
docker compose logs -f game-library

# 停止服务
docker compose down

# 指定端口启动（例如宿主机 8080 端口）
GAME_LIBRARY_PORT=8080 docker compose up -d
```

> **数据持久化说明**：数据库保存在 `./storage/` 目录，刮削下载的图片保存在 `./static/` 下的各个资源子目录，容器升级或重启数据不会丢失。

---

## ⚙️ 环境变量配置说明

参考 `.env.example`，主要配置项如下：

| 配置项 | 说明 | 必填 |
| :--- | :--- | :---: |
| `TWITCH_CLIENT_ID` | Twitch 开发者 Client ID（用于 IGDB 游戏元数据刮削） | 是（若需刮削） |
| `TWITCH_CLIENT_SECRET` | Twitch 开发者 Client Secret | 是（若需刮削） |
| `PROXY_URL` | HTTP/HTTPS 网络代理地址（如 `http://127.0.0.1:7890`） | 否 |
| `STEAM_API_KEY` | Steam Web API Key | 同步 Steam 时必填 |
| `STEAM_ID64` | 用户的 Steam 64 位数字 ID | 同步 Steam 时必填 |
| `PSN_NPSSO` | PlayStation 官方登录 NPSSO 凭据 | 同步 PSN 时必填 |
| `XBOX_API_KEY` | OpenXBL / Xbox API 凭据 | 同步 Xbox 时必填 |

---

## 🛡️ 同步安全与重置管理

- **增量对账**：Steam、Epic、PlayStation、Xbox 同步以「平台 + 平台外部游戏 ID」唯一绑定，同名游戏跨平台独立归档。
- **故障保护**：远端接口异常、网络超时或获取列表为空时，自动跳过删除对账，绝不误删本地藏品；封面下载失败亦保留现有图像。
- **重置同步平台**：如需从零重建指定四大平台的同步库，可通过 `POST /api/sync/reset-requested-platforms` 执行重置，该操作仅清理自动同步数据，不影响 Nintendo、硬件资产、手工录入藏品与本地图片缓存。
- **全局重置**：调用 `POST /api/sync/clear-game-library` 可彻底清空所有游戏主档与关联藏品（保留硬件资产与图片文件）。

---

## 🧪 测试与质量保障

```bash
# 执行完整单元测试集
python -m unittest discover -s tests -v

# 检查 Python 语法与模块编译
python -m compileall -q app
```

---

## 📱 移动端 PWA 安装指引 (iPhone / Android)

- **iOS / iPadOS (Safari)**：
  在 Safari 中打开应用地址，点击底部分享图标 ➔ 选择 **「添加到主屏幕」**，即可获得无顶栏底栏的纯净独立 App 体验。
- **Android (Chrome / Edge)**：
  在浏览器中打开应用地址，点击右上角菜单 ➔ 选择 **「安装应用」** 或 **「添加到主屏幕」**。

