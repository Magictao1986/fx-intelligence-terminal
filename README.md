# FX Intelligence Terminal V1.0

本地优先、可局域网访问的**外汇与跨资产研究终端**：货币强弱、多周期图表、相关性、波动率、宏观/COT 数据、关注列表与保存的工作区——由单进程单端口提供服务。

> **数据诚实是本项目的第一原则。** 每个数字都携带 provider、时间戳与状态（`LIVE / DELAYED / EOD / REFERENCE / HISTORICAL / SIMULATED / UNAVAILABLE`）。不会把数据插值到数据源不支持的周期，也不会把任何派生数字当作 `DXY` 或 `XAUUSD` 呈现。默认 demo 模式下，整个 UI 以横幅标注为 **SIMULATED**。

---

## 1. 快速开始（3 条命令）

```bash
cd fx-intelligence-terminal
make setup     # 创建 backend/.venv，安装 Python 与 Node 依赖
make build     # 构建 React SPA 到 frontend/dist
make run       # 启动 http://127.0.0.1:8000（API 与 UI 同一端口）
```

`make run` 会等待 `/api/v1/health` 并打印 PID 文件位置；用 `bash scripts/stop.sh` 停止。

偏好显式命令时的等价手动步骤：

```bash
python3 -m venv backend/.venv && backend/.venv/bin/pip install -r backend/requirements.txt
cd frontend && npm install && npm run build && cd ..
cd backend && .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

启动时有两个关键设置（见 `.env.example`）：

| 变量 | 默认值 | 含义 |
|---|---|---|
| `DATA_MODE` | `demo` | `demo` = 仅确定性模拟数据（显示横幅）；`live` = 真实公开行情，缺失项降级为 `UNAVAILABLE` |
| `DATABASE_URL` | `sqlite:///./data/fx.db` | 默认 SQLite；任意 PostgreSQL URL 均可（驱动已包含） |

## 2. 局域网访问

```bash
bash scripts/start_lan.sh      # prints the LAN URL, e.g. http://192.168.1.20:8000
```

* Uvicorn 绑定 `0.0.0.0:8000`；同一子网内任意设备可打开 `http://<host-ip>:8000`。
* 用 `hostname -I`（Linux）/ `ipconfig getifaddr en0`（macOS）/ `ipconfig`（Windows）查询 IP。
* 从另一台设备验证：`curl http://<host-ip>:8000/api/v1/health`。
* 必要时在主机防火墙放行该 TCP 端口。**V1.0 无认证**——不要暴露到公网（见 `docs/SECURITY_AUDIT.md`）。

## 3. API Key —— 各自解锁什么

V1.0 在**零 Key** 状态下即可启动并完整测试。Key 为空时该 provider 被禁用，其品种返回 `UNAVAILABLE` 并附说明。

| Key | 无 Key 时状态 | 解锁内容 |
|---|---|---|
| `TWELVE_DATA_API_KEY` | 日内 FX 与 XAUUSD 为 `UNAVAILABLE` | 已实测：免费档解锁 **28 个 FX 货币对的延迟日内 K 线（1m–4h）** 与 **XAU/USD 现货报价**；**DXY 不在免费档品种表内（404）**，保持 `UNAVAILABLE`。免费档 8 次/分钟、800 次/天，**延迟且非商用**——见 `docs/DATA_SOURCE_AUDIT.md` §6.4。 |
| `FRED_API_KEY` | 宏观序列已列出但为空（`UNAVAILABLE`） | CPI、PCE、非农就业、失业率、联邦基金利率、国债收益率、GDP、ECB 政策利率的观测值**及**发布日期。 |

把 Key 放入 `.env`（切勿提交）：`cp .env.example .env`，然后编辑。

无任何 Key 时，`DATA_MODE=live` 下仅 **Frankfurter（ECB 每日参考汇率）** 可用；它不是实时行情：`1D` 原生，`1W` 由完整 `1D` K 线聚合得到，状态 `REFERENCE`，OHLC 为扁平构造（`ohlc_construction="flat"`），`volume = null`。日内周期返回 HTTP 400 `UNSUPPORTED_TIMEFRAME`——这是设计如此，并非缺陷。

## 4. 内置内容

**页面**：Dashboard `/` · 货币强弱 `/strength` · 图表 `/charts` · 相关性 `/correlation` · 波动率 `/volatility` · 宏观 + COT `/macro` · 关注列表 `/watchlist` · 工作区 `/workspace` · 系统 `/system`。

**两套布局，同一套代码**：`Professional Terminal`（深色、紧凑、等宽数字）与 `Modern Dashboard`（浅色、卡片式）通过 CSS 变量 + `data-theme` 在运行时切换；每个页面共用相同的组件、hooks 与 store。

**后端**：FastAPI + SQLAlchemy 2 + Pydantic v2，APScheduler 数据采集，REST + 两条 WebSocket 通道（`/ws/market`、`/ws/dashboard`），provider 抽象（`frankfurter`、`demo`、`twelvedata`、`fred`、`cftc`、`dxy`、`gold`）与纯函数量化引擎（WLS 货币强弱、Pearson / Spearman 相关、ATR / HV / 百分位、EMA/SMA/RSI/MACD/BB）。

**存储**：17 张表（`docs/DATABASE_SCHEMA.md`），全程 UTC，工作区/关注列表在重启后持久保留。

## 5. 自行验证

```bash
# 后端全套测试（也可在仓库根目录执行 pytest）
cd backend  && .venv/bin/python -m pytest
# 前端单元测试、类型检查、生产构建
cd frontend && npm test && npm run typecheck && npm run build
# 浏览器 E2E（首次需安装 Chromium）
cd frontend && npx playwright install chromium && npm run test:e2e
```

对运行中的服务做冒烟检查：

```bash
curl -s localhost:8000/api/v1/health
curl -s "localhost:8000/api/v1/market/candles?symbol=EURUSD&timeframe=1D&limit=5"
curl -s localhost:8000/api/v1/currency-strength
curl -s "localhost:8000/api/v1/market/candles?symbol=EURUSD&timeframe=1h"   # live mode: 400
```

### 数据覆盖与部分样本

分析响应包含 `coverage`：请求数、成功数、缺失品种及原因、stale 品种、样本起止时间。
货币强弱另含 `identifiable_currencies` / `unidentifiable_currencies` / `complete_ranking` / `change_comparable`。
断连货币返回 `null`，不参与排名；`complete_ranking=false` 表示只提供部分样本排名。
可识别货币集合与上一期不同时（例如新增一条连接边），`change` 返回 `null`、`change_reason=COVERAGE_SET_CHANGED`，并给出 `COVERAGE_CHANGED` 警告——零和约束中心化改变造成的整体平移不是行情变化。
Twelve Data 请求按 `TWELVEDATA_RPM` 做严格滑动窗口限流（任意 60 秒内不超过该次数，默认 8），队列等待上限由 `TWELVEDATA_QUEUE_TIMEOUT`（默认 240 秒）控制；超时会返回明确的 stale 标记或缺失原因，不静默伪造数据。
每个 UTC 日另有本地额度硬上限 `TWELVEDATA_DAILY_LIMIT`（默认 800），计数持久化在 `TWELVEDATA_BUDGET_FILE`，重启不清零；额度用尽后不再发出上游请求，`/api/v1/providers/status` 会返回 `budget` 明细。
前端波动率与强弱页面默认只请求当前周期，其他周期需手动添加，避免一次打开页面触发 6×28 次上游请求。

## 6. 文档

| 文档 | 内容 |
|---|---|
| `docs/ARCHITECTURE.md` | 模块边界、数据流、故障隔离 |
| `docs/API_SPEC.md` | 冻结的 REST + WebSocket 契约、统一响应包（envelope）、错误码 |
| `docs/ADR/` | 5 份架构决策记录（单体、默认 SQLite、数据诚实、前端技术栈、量化模型） |
| `docs/DATA_SOURCE_AUDIT.md` | 各 provider 的配额 / 延迟 / 许可 / 决策表 |
| `docs/DATA_ARCHITECTURE.md`, `DATA_DICTIONARY.md` | provider 层、质量校验、字段字典 |
| `docs/QUANT_MODELS.md` | 数学、输入/输出、边界情形、已知限制 |
| `docs/OPEN_SOURCE_AUDIT.md`, `OPEN_SOURCE_REUSE_PLAN.md` | 仓库证据与 A/B/C/D 决策 |
| `docs/DESIGN_SYSTEM.md`, `UX_SPEC.md`, `DESIGN_TOKENS.md` | 视觉系统与页面蓝图 |
| `docs/FRONTEND_ARCHITECTURE.md` | SPA 结构、数据层、能力矩阵门禁 |
| `docs/DATABASE_SCHEMA.md` | 17 张表、索引、SQLite↔PostgreSQL 说明 |
| `docs/DEPLOYMENT.md`, `SECURITY_AUDIT.md` | 三种部署模式、威胁模型、Key 处理 |
| `docs/QA_REPORT.md`, `BUG_TRACKER.md`, `ACCEPTANCE_REPORT.md` | 独立审计结果 |
| `docs/USER_MANUAL.md` | 日常使用说明 |
| `docs/AGENT_TASK_BOARD.md`, `PROJECT_STATUS.md`, `INTEGRATION_LOG.md` | 项目治理 |

## 7. 已知限制（判断前请先阅读）

1. **Docker 产物未在构建环境中执行**（无 docker 守护进程）。`Dockerfile` / `docker-compose.yml` 已交付，仅做静态校验。
2. **PostgreSQL 已支持，但本环境未连接到实时服务器**。
3. 无 `TWELVE_DATA_API_KEY` / `FRED_API_KEY`：日内 FX、`XAUUSD` 及全部宏观序列为 `UNAVAILABLE`。`DXY` 即使配置免费档 Key 仍为 `UNAVAILABLE`（供应商不提供该符号），详见 `docs/DATA_SOURCE_AUDIT.md` §6.4。CFTC 在本机网络被 403 拦截，保持 `UNAVAILABLE`。
4. 现货外汇无统一成交量；成交量为 `null`，成交量面板隐藏。
5. 无认证/授权——仅限本地与局域网使用。
6. 货币强弱历史为按周期的快照；每次请求仅持久化最新值。

## 8. 许可证

项目代码：MIT。第三方组件及其许可证：`THIRD_PARTY_NOTICES.md`（Apache-2.0 组件如 Apache ECharts 与 TradingView Lightweight Charts 需要署名；见 notices 文件）。
