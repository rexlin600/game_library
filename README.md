# 🎮 Game Library (全平台游戏海报墙与个人资产管理库)

专为游戏玩家（PS5 / PS4 / Nintendo Switch 1&2 / Xbox / PC Steam 等全平台）打造的影视 NAS 风格（Plex / Emby / Jellyfin 体验）单体游戏资产管理库。前后端一体化极简设计，无需繁琐的前端构建步骤，开箱即用。

---

## 📂 一体化工程结构

```text
game_library/
├── app/                      # Python 核心业务 (FastAPI + SQLAlchemy)
│   ├── api/                  # 接口路由 (scrape 刮削, games 资产, stats 看板)
│   ├── core/                 # 配置 & 数据库连接
│   ├── models/               # 数据模型 (Game & UserCollection)
│   ├── schemas/              # Pydantic 校验模型
│   ├── services/             # IGDB 刮削与图片本地缓存服务
│   └── main.py               # FastAPI 服务入口
├── static/                   # 静态资源与前端单页应用
│   ├── index.html            # 影视 NAS 响应式海报墙 (Vue3 + Tailwind + PWA)
│   ├── manifest.json         # PWA 主屏幕安装配置
│   ├── sw.js                 # 离线缓存 Service Worker
│   ├── covers/               # 本地持久化海报封面
│   └── banners/              # 本地持久化背景大图
├── storage/                  # 本地 SQLite 数据库 (game_vault.db)
├── seed_data.py              # 初始演示数据注入脚本
├── requirements.txt          # Python 依赖清单
├── .env                      # 环境变量配置 (Twitch IGDB Key)
├── Dockerfile                # Docker 镜像构建
├── docker-compose.yml        # NAS (群晖/极空间/绿联) 一键部署
└── README.md
```

---

## 🚀 快速启动

### 1. 本地直接运行

```bash
cd game_library

# 安装依赖
pip install -r requirements.txt

# (可选) 注入初始演示数据 (王国之泪、黑神话、马力欧、艾尔登法环)
python seed_data.py

# 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

打开浏览器访问：[http://localhost:8000](http://localhost:8000)

---

### 2. Docker / NAS 一键启动

```bash
cd game_library
docker-compose up -d --build
```

## 同步安全与重置

- Steam、Epic、PlayStation、Xbox 同步以“平台 + 平台外部游戏 ID”识别藏品；同名游戏不会跨平台共用同步关联。
- 远端清单读取失败、取消或不完整时，不会触发删除对账；封面下载失败也不会清空现有封面。
- 如需从零重建上述四个平台的同步库，可调用 `POST /api/v1/sync/reset-requested-platforms`，再分别完成一次全量同步。该接口只逻辑清理这四个平台的自动同步数字版，绝不影响 Nintendo、硬件、手工藏品、公共游戏档案或本地图片文件。
- 如需彻底清空所有游戏数据（含公共 `game_repo` 主档），可调用 `POST /api/v1/sync/clear-game-library`。它会物理删除游戏主档及游戏藏品，但不会影响硬件、封面文件和配置。

---

## 📱 移动端与 PWA 使用体验 (iPhone / Android)

- **iPhone 用户**：在 Safari 浏览器中打开 `http://<你的NAS或电脑IP>:8000`，点击底部分享按钮 -> 选择 **「添加到主屏幕」**，即可像独立 App 一样全屏无地址栏沉浸浏览。
- **Android 用户**：在 Chrome 浏览器中打开，点击右上角菜单 -> 选择 **「安装应用 / 添加到主屏幕」**。
