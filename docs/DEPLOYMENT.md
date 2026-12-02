# 部署指南 — FX Intelligence Terminal V1.0

> 适用读者：运维 / DevOps。本文覆盖本地单机、局域网暴露与 Docker Compose
> 三种部署方式。V1.0 为模块化单体：单个 FastAPI 进程在 **8000** 端口同时提供
> REST API、WebSocket 通道与编译后的前端 SPA（`frontend/dist`）。

## 0. 环境事实（记录于构建主机）

| 项目 | 取值 |
|---|---|
| 操作系统 | Linux（云主机） |
| Python | 3.12.11，虚拟环境位于 `backend/.venv`（依赖已安装） |
| Node | 22.23.4，npm 10.9.9 |
| Docker | **未安装**（`docker` 命令缺失）— 见 § 9 |
| 默认数据库 | SQLite `sqlite:///./data/fx.db`（WAL 模式） |
| Provider 密钥 | 未配置；`TWELVE_DATA_API_KEY` / `FRED_API_KEY` 为空 |
| 应用启动命令（已冻结） | `cd backend && .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000` |

与部署相关的仓库目录结构：

```
fx-intelligence-terminal/
├── backend/            # FastAPI app, requirements.txt, .venv
├── frontend/           # React + Vite; build output → frontend/dist
├── deployment/         # Dockerfile.backend, entrypoint.sh, nginx.conf.example
├── docker-compose.yml
├── scripts/            # start_local / start_lan / stop / build_frontend / backup_db
├── docs/
└── data/               # created at runtime; holds the SQLite file (mounted in compose)
```

---

## 1. 前置条件

- Python 3.12+ 与 `python3-venv`
- Node.js 22+ 与 npm
-（可选）Docker Engine + Compose 插件，仅容器部署路径需要

所有本地脚本均不需要 sudo。§ 4 中的防火墙命令由运维人员自行执行。

---

## 2. 部署方式 A — 本地单机（裸机 / 虚拟环境）

### 2.1 首次初始化

```bash
# From the repository root
make setup
# Equivalent to: bash scripts/setup_env.sh
```

该命令创建 `backend/.venv`，安装 `backend/requirements.txt`，并为前端执行
`npm ci`。

### 2.2 构建前端（若尚未构建）

```bash
make build
# Equivalent to: bash scripts/build_frontend.sh
```

产物写入 `frontend/dist`。后端将该目录挂载为 SPA 根目录；若目录缺失，API
仍会启动，并以“前端未构建”提示页代替界面。

### 2.3 启动

```bash
make run
# Equivalent to: bash scripts/start_local.sh
```

脚本会：
1. 校验后端虚拟环境与前端构建产物（缺失则构建 SPA）；
2. 后台启动 uvicorn，PID 记录到 `run/uvicorn.pid`；
3. 轮询 `http://127.0.0.1:8000/api/v1/health` 直到返回 200；
4. 打印 PID、本地地址、健康检查地址与日志路径。

使用 `PORT=8011 make run` 可覆盖端口。

### 2.4 停止

```bash
bash scripts/stop.sh
```

读取 PID 文件，优雅停止进程（SIGTERM；若 5 秒内未退出则 SIGKILL），并删除
PID 文件。

### 2.5 验证

```bash
curl http://127.0.0.1:8000/api/v1/health
```

健康响应示例（构建主机上 8011 端口的真实输出）：

```json
{"data":{"status":"ok","version":"1.0.0","mode":"demo","time_utc":"2026-12-02T03:07:20Z","database":"ok","providers":[{"name":"demo","healthy":true},{"name":"fred","healthy":false},{"name":"cftc","healthy":false}]},"meta":{"status":"UNAVAILABLE","provider":"system","generated_at":"2026-12-02T03:07:20Z","warnings":[]}}
```

> 未配置 API 密钥时，标记为 `healthy:false` 的 provider 条目属预期；演示
> provider 提供模拟数据。

---

## 3. 部署方式 B — 局域网访问

应用绑定 `0.0.0.0:8000`，只要防火墙放行入站 TCP 8000，同一网络内的其他设备
即可访问。

### 3.1 在主机上启动

```bash
bash scripts/start_local.sh
```

### 3.2 查看局域网地址与访问 URL

```bash
bash scripts/start_lan.sh
```

脚本检测一个非回环 IPv4 地址（优先 `hostname -I`，回退 `ip route get`），并
打印：

```
LAN IP : 192.168.x.x
URL    : http://192.168.x.x:8000/
Health : http://192.168.x.x:8000/api/v1/health
```

脚本还会检查 8000 端口是否在监听（使用 `ss`），并打印相应的防火墙命令。

### 3.3 放行防火墙（由运维人员执行）

Debian/Ubuntu（ufw）：

```bash
sudo ufw allow 8000/tcp
```

RHEL/Fedora（firewalld）：

```bash
sudo firewall-cmd --add-port=8000/tcp --permanent
sudo firewall-cmd --reload
```

### 3.4 从另一台设备验证

```bash
curl http://<LAN_IP>:8000/api/v1/health
```

返回 200 且 `"status":"ok"` 即确认局域网可达。在浏览器打开
`http://<LAN_IP>:8000/` 即可使用终端。

> CORS 说明：同源浏览器请求始终可用。若 SPA 由独立的开发源提供（例如运行在
> :3000 的 Vite 开发服务器），需将该源加入 `.env` 中的 `CORS_ORIGINS`。
> 参见 `docs/SECURITY_AUDIT.md` § CORS。

---

## 4. 部署方式 C — Docker Compose

### 4.1 默认 profile（SQLite，单容器）

```bash
docker compose up --build
```

- 服务 `app` 构建 `deployment/Dockerfile.backend`（多阶段：Node 22 构建 SPA，
  Python 3.12-slim 运行 API）。
- 发布端口 `8000:8000`。
- 主机上的 `./data` 挂载到 `/app/backend/data`（SQLite 文件与导出产物在容器
  重启后保留）。
- 环境变量从 `.env` 加载（该文件可选；文件缺失不会中断 compose 运行）。
- 容器健康检查经回环地址调用 `GET /api/v1/health`。
- 重启策略：`unless-stopped`。

### 4.2 PostgreSQL profile（按需启用）

PostgreSQL **仅**在 `postgres` profile 下启动：

```bash
docker compose --profile postgres up --build
```

- 服务 `db` 使用 `postgres:16-alpine`，挂载命名卷 `pgdata`。
- 凭据取自 `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB`（见
  `.env.example`）；正式使用前请修改默认密码。
- `app` 等待 `db` 报告健康（`depends_on: condition: service_healthy`）；该
  依赖仅在 profile 激活时生效。

### 4.3 停止 / 拆除

```bash
docker compose down            # stop app (default profile)
docker compose --profile postgres down
```

### 4.4 可选 nginx 反向代理

`deployment/nginx.conf.example` 是面向未来公网部署的参考配置（TLS 终结、
`/ws` 升级头、`/api` 代理）。默认**未启用**。如需使用，在 `public` profile
后增加一个 nginx 服务并挂载准备好的配置。V1.0 自身不终结 HTTPS。

---

## 5. 数据库：SQLite → PostgreSQL 切换

### 5.1 切换步骤

1. 复制 `.env.example` 为 `.env` 并编辑：
   ```bash
   cp .env.example .env
   ```
2. 设置 PostgreSQL `DATABASE_URL`，例如：
   ```
   DATABASE_URL=postgresql+psycopg://fx:changeme@db:5432/fx_terminal
   ```
   - 裸机部署：将 `db` 替换为 PostgreSQL 主机名 / IP。
   - Compose：使用服务名 `db` 与 `postgres` profile（§ 4.2）。
3. 确认 PostgreSQL 驱动已安装（见 § 5.2）。
4. 重启应用。表结构在启动时由数据库初始化器创建；种子数据在 lifespan 中
   加载。

### 5.2 PostgreSQL 驱动

`backend/requirements.txt` 已固定 `psycopg[binary]==3.2.3`（psycopg 3），因此
URL scheme 必须为 `postgresql+psycopg://`（而非 `psycopg2`）。驱动已存在于
`backend/.venv`：

```bash
backend/.venv/bin/python -c "import psycopg; print(psycopg.__version__)"   # 3.2.3
```

> 驱动导入已验证；但与真实 PostgreSQL 服务器的实际连接在本环境**尚未**演练
> —— 列入 § 9。

### 5.3 迁移既有 SQLite 数据

V1.0 不提供自动化的 SQLite→PG 数据迁移。对于既有 SQLite 文件：使用专用迁移
工具导出逻辑数据，核对行数与品种代码后再载入 PostgreSQL。请先备份 SQLite
文件（§ 6）。

---

## 6. 备份与恢复

### 6.1 备份（SQLite）

```bash
make backup
# Equivalent to: bash scripts/backup_db.sh
```

- 读取 `DATABASE_URL`（先取环境变量，再取 `.env`，默认 SQLite 路径）。
- 若存在 `sqlite3` CLI，使用 `.backup` 获得一致性在线副本；否则通过 Python
  `shutil` 拷贝文件。
- 写入带时间戳的文件 `./backups/fx-YYYYmmdd-HHMMSS.db`，权限 `6000`。

PostgreSQL 备份使用 `pg_dump`；若 CLI 缺失，脚本会打印所需命令（见
`scripts/backup_db.sh`）。

### 6.2 恢复（SQLite）

1. 停止应用：`bash scripts/stop.sh`。
2. 用备份替换数据库文件（默认 `backend/data/fx.db`）：
   ```bash
   cp backups/fx-YYYYmmdd-HHMMSS.db backend/data/fx.db
   ```
3. 重启：`bash scripts/start_local.sh`。

### 6.3 备份计划

单机 V1.0 部署中，建议在导入 / 批处理任务之后执行 `make backup`，或通过每日
cron 定时运行。至少保留最近 7 份备份。任何主机级快照都必须包含 Compose 卷
`pgdata` 与主机目录 `./data`。

---

## 7. 日志

| 位置 | 内容 |
|---|---|
| `run/app.log` | 本地启动进程的 uvicorn 标准输出 / 标准错误 |
| 容器日志 | `docker compose logs app`（`app` 服务的标准输出 / 标准错误） |

日志行格式为 `timestamp LEVEL logger message`。密钥脱敏过滤器会掩盖看起来像
密钥 / 令牌 / 密码的值（见 `backend/app/core/logging.py`）。Provider API 密钥
绝不写入日志，也绝不发送给前端。

---

## 8. 升级流程

1. 备份数据库（`make backup`）。
2. 拉取新代码 / 检出发布标签。
3. 重新初始化环境：`make setup`（安装新增依赖）。
4. 重新构建 SPA：`make build`。
5. 重启：`make run`（容器部署则用 `docker compose up --build`）。
6. 验证健康：`curl http://127.0.0.1:8000/api/v1/health`。
7. 检查 `run/app.log` 中的启动告警或 provider 错误。

回滚：停止应用，恢复上一份数据库备份，检出此前的发布标签后再重启。

---

## 9. 未在本环境验证的部分

构建主机**没有 Docker 守护进程**，也没有可达的 PostgreSQL 实例。因此下列
内容仅经过静态校验（YAML 解析、路径 / 端口自检、shell 语法），在投入生产
前必须在装有 Docker / PostgreSQL 的机器上重新验证：

1. **容器构建与运行** —— `deployment/Dockerfile.backend` 与
   `docker-compose.yml` 尚未被执行。已静态核对：
   - Compose 文件可由 `python -c "import yaml; yaml.safe_load(...)"` 解析；
   - 构建上下文为仓库根目录；`COPY` 路径与实际布局一致
     （`frontend/package.json`、`frontend/package-lock.json`、
     `backend/requirements.txt`、`backend/app`、构建产物 `frontend/dist`）；
   - 发布端口 `8000:8000`；容器健康检查目标为 `/api/v1/health`；非 root 用户
     `appuser`；数据卷 `./data:/app/backend/data`。
   - 在 Docker 主机上复查：`docker compose up --build` 后 `app` 达到健康状态，
     SPA 在 `/` 正常加载，SQLite 文件在 `./data` 下持久保留。

2. **PostgreSQL 连接** —— 未建立真实 PG 连接。`db` 服务
   （`postgres:16-alpine`）、其 `pg_isready` 健康检查与
   `depends_on: service_healthy` 接线均为静态核对。注意 § 5.2 所述 PG 驱动。

3. **PostgreSQL 数据迁移** —— V1.0 不存在自动化 SQLite→PG 迁移；§ 5.3 描述了
   手动路径。

4. **HTTPS / 公网暴露** —— V1.0 不终结 TLS，也没有认证层。nginx 示例
   （`deployment/nginx.conf.example`）仅为前瞻性参考。在补齐
   `docs/SECURITY_AUDIT.md` § 公网部署检查清单 中的事项之前，不要将 V1.0
   应用直接暴露到公网。

---

## 10. 故障排查

| 症状 | 可能原因 | 处理 |
|---|---|---|
| `Address already in use` / 8000 端口被占用 | 另一进程占用 8000 | 停止该进程，或以 `PORT=8011 make run` 启动；用 `ss -ltnp | grep 8000` 核对 |
| 健康检查返回 `database:"error"` | 数据库文件被锁、目录缺失，或 `DATABASE_URL` 有误 | 查看 `run/app.log`；确认 `backend/data` 存在且可写；复查 `DATABASE_URL` |
| 某 provider 显示 `healthy:false` / 无数据 | API 密钥缺失或无效、上游不可用，或处于演示模式 | 在 `.env` 中设置 provider 密钥；核对上游可达性；演示数据仍可渲染 |
| SPA 返回 404 / “前端未构建”提示 | `frontend/dist` 缺失或过期 | 运行 `make build`；浏览器强制刷新 |
| 独立开发源下浏览器报 CORS 错误 | 该源未列入 `CORS_ORIGINS` | 将确切的 `http://host:port` 源加入 `.env` 中的 `CORS_ORIGINS` 并重启 |
| 局域网设备无法打开应用 | 防火墙拦截 8000，或仅绑定回环地址 | 应用 § 3.3 防火墙规则；确认进程监听 `0.0.0.0:8000` 而非 `127.0.0.1` |
| 时间 / 时间戳显示异常 | 主机时区与 UTC 不一致 | API 输出 UTC ISO-8601（`time_utc`）；核对主机时钟与 NTP 同步；前端按本地时区渲染 |
| 容器不健康 | 应用启动失败，或健康检查超时 | `docker compose logs app`；核对环境变量与挂载数据目录权限 |

### 复现本地运行

```bash
cd /home/user/Doubao/chats/38457962135291906/fx-intelligence-terminal
make setup
make build
PORT=8011 bash scripts/start_local.sh
curl http://127.0.0.1:8011/api/v1/health
bash scripts/stop.sh
```
