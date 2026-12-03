# 安全审计 — FX Intelligence Terminal V1.0

> 范围：A7 DevOps / 安全切片负责的部署、配置与代码路径。本审计反映 V1.0
> 基线（单一运维人员、本地单机或受信任局域网）。本文**不构成**认证结论。
> 标记为“HARDENING”的发现项，在任何公网部署前必须关闭。

## 1. 威胁模型

### 1.1 受保护资产

| 资产 | 描述 | 敏感程度 |
|---|---|---|
| Provider API 密钥 | 保存在后端的 Twelve Data / FRED 凭据 | 高 —— 泄露可导致配额滥用 / 计费暴露 |
| 本地行情与分析数据 | 报价、K 线、自选列表、工作区、计算信号 | 中 |
| 应用状态 | 订阅关系、内存缓存、定时采集任务 | 中 |

### 1.2 参与者与假设

- **受信任运维人员**：在本地运行应用，掌握主机与局域网。
- **普通局域网对等方**：同一网络中的另一台设备；无凭据。
- **恶意网站**：可在受害者浏览器中打开 SPA，并与应用的 REST/WebSocket
  端点通信（跨源风险）。

V1.0 假定部署位于受信任网络之后、不存在恶意对等方。V1.0 **没有认证与鉴权
层**；任何能够访问该端口的源都可访问全部端点。

### 1.3 信任边界

- 浏览器 ↔ 后端：默认同源；跨源由 CORS 白名单控制。
- 后端 ↔ Provider：仅出站 HTTPS；密钥不离开后端。
- 后端 ↔ 数据库：本地文件（SQLite）或私有 Compose 网络（PostgreSQL）。

---

## 2. 密钥与机密管理

| 控制项 | 状态 | 证据 |
|---|---|---|
| 密钥从环境变量 / `.env` 加载，不硬编码 | 已实现 | `backend/app/core/config.py`（`twelvedata_api_key`、`fred_api_key`） |
| `.env` 绝不提交到 Git | 已实现 | `.gitignore` 忽略 `.env*`；`git status --porcelain | grep -i "\.env$"` 返回为空 |
| 机密不发送给前端 | 已实现 | 配置仅后端持有；无路由返回 provider 密钥 |
| 日志脱敏 | 已实现 | `backend/app/core/logging.py` 对消息与参数中类似密钥 / 令牌 / 机密 / 密码的值做掩盖 |
| 示例文件仅含占位符 | 已实现 | `.env.example` 仅提供空密钥 / 默认 `changeme` 密码；无真实值 |

**建议**

- 轮换任何曾被粘贴到受版本控制文件、聊天记录或日志中的 provider 密钥。
- 在共享主机上，将 SQLite / 数据目录设为仅属主可访问（数据目录 `chmod 700`）。
- 在 Compose 中，避免将 `POSTGRES_PASSWORD` 留在 shell 历史里；通过机密管理
  或交互式提示提供，而非提交到 `.env`。

---

## 3. 输入校验

| 输入 | 代码中的校验 | 备注 |
|---|---|---|
| `symbol` | 在种子品种注册表中查询（`_check_symbol`）；未知品种抛出 `InvalidSymbolError` | 基于数据库的允许列表，而非硬编码枚举 |
| `timeframe` | 对照分品种支持矩阵检查（`_check_timeframe`）；不支持的值抛出专用错误 | 错误详情中返回支持集合 |
| WebSocket 消息 | 从 JSON 解析 `action`/`symbols`；未知动作被忽略 | 尚无严格 schema 校验（HARDENING） |
| 查询参数 | FastAPI `Query(...)` 绑定；格式错误的输入返回 4xx 信封 | 见 `backend/app/api/market.py` |

**残留风险**：畸形或超大的 WS 帧、以及含大量品种的负载，尚未做限流或
schema 校验。

---

## 4. 注入防护（SQL / 命令 / 路径）

### 4.1 SQL 注入

- 所有数据库访问均经 **SQLAlchemy 2.0** ORM / Core，使用绑定参数；值从不
  拼接进 SQL 字符串。
- 原生 SQL 仅限静态语句：健康检查中的 `SELECT 1`，以及
  `backend/app/db/session.py` 中的 SQLite `PRAGMA` 设置。
- 在 `backend/app` 中未发现动态表名 / 列名，也未发现字符串拼接的 `WHERE`
  子句。

### 4.2 命令 / 路径注入

- 本地脚本使用由脚本位置推导的固定路径；无运维人员输入被传入 shell。
- 后端不调用本地 shell，也不用不可信输入派生 OS 命令。

### 4.3 ORM 参数化查询 —— 证据

```text
session.execute(delete(CurrencyStrength).where(CurrencyStrength.timeframe == timeframe))
session.execute(select(MacroObservation).where(...))
```

过滤条件使用绑定参数；`timeframe` / 品种值在使用前已校验（§ 3）。

---

## 5. CORS 策略

| 设置项 | V1.0 取值 |
|---|---|
| 允许源 | 取自 `CORS_ORIGINS`（默认：localhost/127.0.0.1 开发源） |
| 允许凭据 | 显式白名单时为 `true`；仅当用户显式设 `CORS_ORIGINS=*` 时为 `false` |
| 允许方法 | `*` |
| 允许头 | `*` |

- 同源浏览器请求不受 CORS 影响。
- 跨源访问仅限 `CORS_ORIGINS` 中显式列出的源；不要在携带凭据时使用 `*`。
- 需要从独立 Web 客户端调用 API 的局域网源必须显式添加，例如
  `http://192.168.1.20:8000`。

**HARDENING**：将允许的方法 / 头收窄到 SPA 实际使用的范围；在任何跨源部署
前复核 `allow_credentials=true`。

---

## 6. WebSocket：连接处理与清理

代码：`backend/app/ws/market_ws.py`、`backend/app/ws/dashboard_ws.py`。

- 每条已接受连接各自持有自己的订阅集合；状态不在客户端间共享。
- 断开时（`WebSocketDisconnect`、畸形帧或传输中断），`finally` 块：置位停止
  事件、取消推送任务、清空订阅集合。连接关闭后无逐条连接的循环泄漏。
- 推送失败被隔离到出错的连接，并以 `warning`/`info` 级别记录。

**残留缺口（HARDENING）**

- 对并发 WebSocket 连接**没有全局上限**；连接洪泛可能耗尽文件描述符 / 内存。
- 握手除 CORS 中间件外，未做显式 `Origin` 白名单校验。
- 消息在处理前未做大小限制或 schema 校验。

---

## 7. 依赖漏洞扫描

### 7.1 Python 环境

针对 `backend/.venv` 执行的命令：

```bash
backend/.venv/bin/pip list --format=freeze
```

真实输出（构建主机上安装的锁定版本）：

```text
annotated-types==0.8.0
anyio==4.16.0
APScheduler==3.11.0
certifi==2026.11.20
click==8.5.1
fastapi==0.115.6
greenlet==3.5.6
h11==0.16.0
httpcore==1.0.9
httptools==0.9.0
httpx==0.28.1
idna==3.20
iniconfig==2.3.1
numpy==2.2.1
packaging==26.4
pandas==2.2.3
pip==26.3
pluggy==1.7.0
pydantic==2.10.4
pydantic_core==2.27.2
pydantic-settings==2.7.0
pytest==8.3.4
pytest-asyncio==0.25.0
python-dateutil==4.0.0
python-dotenv==1.0.1
pytz==2026.6
PyYAML==6.0.4
scipy==1.15.0
SQLAlchemy==2.0.36
starlette==0.41.3
typing_extensions==4.16.0
tzdata==2026.6
tzlocal==5.4.5
uvicorn==0.34.0
uvloop==0.23.0
watchfiles==1.3.0
websockets==14.1
```

> 此处不下达 CVE 结论：本机无离线漏洞数据库。发布前请重新运行维护良好的
> 扫描器（例如针对 PyPI/GHSA 的 `pip-audit`）。注意 `PyYAML` 为传递依赖，需
> 保持补丁更新。

### 7.2 前端（npm）

在 `frontend/` 中执行的命令：

```bash
npm audit --json
```

**结果：失败 —— 审计端点不可达。** 真实错误摘要：

```text
npm warn audit 404 Not Found - POST https://registry.npmmirror.com/-/npm/v1/security/audits/quick
  - [NOT_IMPLEMENTED] /-/npm/v1/security/* not implemented yet
npm error audit endpoint returned an error (statusCode 404)
```

原因：所配置的 npm 镜像源（npmmirror）未实现安全审计端点，因此 `npm audit`
无法从本环境查询漏洞公告数据库。

**要获得真实的前端审计**，请在可访问注册表的网络上运行：

```bash
cd frontend
npm audit            # summary
npm audit --json     # machine-readable advisories
```

在此之前，将前端依赖风险视为**未评估**；发布前优先将直接依赖升级到各自
最新的已补丁次版本。

### 7.3 许可证状况

直接依赖均为宽松许可（MIT / BSD-3-Clause / Apache-2.0 / ISC）。见
`THIRD_PARTY_NOTICES.md`。截至 V1.0，**未捆绑任何 AGPL 组件**。

---

## 8. 公网部署检查清单（暴露到互联网前必须完成）

在下列全部事项关闭之前，V1.0 **不得**直接部署到公网：

- [ ] **认证**：登录 / 会话或令牌认证；保护每个端点与 WebSocket 握手。
- [ ] **鉴权**：对自选列表、工作区及未来任何写操作做按用户的访问控制。
- [ ] **HTTPS / TLS**：在反向代理或负载均衡器处终结 TLS（见
      `deployment/nginx.conf.example`）；HTTP 重定向到 HTTPS；固定证书。
- [ ] **限流**：按客户端限制 REST 与 WebSocket 连接；拒绝超大负载。
- [ ] **审计日志**：记录认证事件、数据访问与管理操作；日志防篡改并对机密
      脱敏。
- [ ] **机密卫生**：移除默认 `POSTGRES_PASSWORD`；通过管理器注入机密，而非
      提交到文件。
- [ ] **依赖扫描**：`pip-audit`/`npm audit` 成功执行，无未修复的高危或严重
      发现。
- [ ] **传输加固**：收窄 CORS 源；移除未使用的 HTTP 方法与头。

---

## 9. 风险登记表

| 编号 | 风险 | 等级 | 影响 | 缓解措施 | 状态 |
|---|---|---|---|---|---|
| R-01 | 可达端口上的端点无认证 | 高 | 任何局域网 / 客户端均可读取行情数据、自选列表与工作区；端点被滥用 | 绑定受信任网络；公网暴露前补充认证；防火墙将 8000 限定到受信任对等方 | 待处理（HARDENING） |
| R-02 | Provider API 密钥经日志或响应泄露 | 高 | 配额滥用、计费 / 凭据暴露 | 密钥仅后端环境配置；日志脱敏过滤器；绝不提交 `.env`；泄露即轮换 | 部分缓解 |
| R-03 | 经未净化输入的 SQL 注入 | 中 | 数据外泄 / 损坏 | SQLAlchemy 绑定参数；品种 / timeframe 校验；无动态 SQL | V1.0 代码中已缓解 |
| R-04 | WebSocket 连接洪泛 / 连接数无上限 | 中 | 资源耗尽、服务降级 | 增加全局连接上限、按客户端限流、消息大小限制、Origin 校验 | 待处理（HARDENING） |
| R-05 | CORS 方法 / 头仍为 `*` | 低 | 仅显式白名单源可跨源访问；公网仍无认证 | 收窄方法 / 头；公网部署前增加认证与 TLS | 部分缓解（HARDENING） |
| R-06 | 存在漏洞依赖（前端未扫描） | 中 | 浏览器 / 后端已知 CVE 被利用 | 运行维护良好的扫描器；跟踪上游补丁；定期固定并升级版本 | 待处理 —— 离线阻塞审计 |
| R-07 | SQLite 文件 / 备份可被其他本地用户读取 | 低–中 | 本地数据泄露 | 文件 / 目录仅属主权限（备份 `chmod 600`，数据目录 `700`）；限制主机账户 | 部分缓解 |
| R-08 | 缺少操作审计轨迹 | 低–中 | 滥用难以察觉；事件复盘困难 | 生产前为认证与写操作补充结构化审计日志 | 待处理（HARDENING） |
| R-09 | Compose 示例中的 PostgreSQL 默认密码 | 中 | 原样部署可致数据库失陷 | 强制非默认密码；记录机密注入方式；默认配置应明确报错 | 待处理（HARDENING） |

---

## 10. 本环境已执行的验证

- `docker-compose.yml` 解析：`python -c "import yaml; yaml.safe_load(open('docker-compose.yml'))"`
  —— 成功；服务 `app`、`db`；命名卷 `pgdata`。
- 全部 shell 脚本通过 `bash -n`（语法检查）。
- 本地运行在 **8011** 端口验证：`scripts/start_local.sh` 构建 SPA、启动
  uvicorn，`/api/v1/health` 返回 HTTP 200；`scripts/stop.sh` 终止进程后端口
  关闭。
- `make help` 列出全部目标；必需目标齐备：`setup`、`dev`、`build`、`run`、
  `test`、`lint`、`docker-up`、`docker-down`。
- `.gitignore` 覆盖 `.venv`、`node_modules`、`dist`、`*.db`、`.env`、
  `__pycache__`、`.pytest_cache`、`.coverage`、`*.log`；无 `.env` 被跟踪。

此处**未**验证的事项（无 Docker 守护进程、无真实 PostgreSQL）见
`docs/DEPLOYMENT.md` § 9。


## 二次审计收口（2026-12-03）

- 默认 `CORS_ORIGINS` 已改为 `http://localhost:8000,http://127.0.0.1:8000`，不再默认通配。
- 局域网或独立开发源必须显式配置；通配符仅为兼容选项，且开启时禁用凭据。
- 本版本仍无认证/授权，不应暴露到公网；CORS 不是访问控制或认证替代品。
