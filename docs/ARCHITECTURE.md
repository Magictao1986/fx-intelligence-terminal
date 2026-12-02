# FX Intelligence Terminal V1.0 — 架构

负责人：A0（主协调者）。状态：**已冻结（FROZEN）**（见 `docs/ADR/`）。

## 1. 系统形态

模块化单体，单进程，单端口。

```
Browser / LAN client
        │  HTTP  :8000  +  WebSocket /ws/*
        ▼
┌──────────────────────────────────────────────────────────┐
│ FastAPI application (backend/app/main.py)                │
│                                                          │
│  api/        REST routers (market, analysis, macro,      │
│              watchlist, workspaces, providers, health)   │
│  ws/         /ws/market, /ws/dashboard                   │
│  services/   orchestration: quote service, analysis      │
│              service, macro service, scheduler           │
│  providers/  Provider interface + implementations        │
│              (frankfurter, demo, fred, twelvedata,       │
│               cftc, dxy, gold)                           │
│  quant/      pure functions: strength, correlation,      │
│              volatility, indicators (no I/O)             │
│  db/         SQLAlchemy 2 models, session factory        │
│  core/       settings, enums, validation, logging        │
│  static/     mounted frontend/dist (SPA fallback)        │
└───────────────┬──────────────────────────────────────────┘
                │ SQLAlchemy
                ▼
        SQLite (default) / PostgreSQL (docker-compose)
```

前端为构建到 `frontend/dist` 的 Vite SPA，由 FastAPI 挂载在 `/`；单个 `uvicorn` 进程在单端口同时提供 API + UI（局域网可访问）。

## 2. 模块归属（文件归属为独占）

| 路径 | 负责人 | 内容 |
|---|---|---|
| `backend/app/core/` | A4 | 设置、枚举、错误、日志 |
| `backend/app/db/` | A4 | 模型、会话 |
| `backend/app/providers/` | A4 | provider 接口 + 实现 |
| `backend/app/services/` | A4 | 编排、调度器 |
| `backend/app/api/` | A4 | REST 路由 |
| `backend/app/ws/` | A4 | WebSocket 处理器 |
| `backend/app/quant/` | A3 | 纯量化函数 |
| `backend/tests/quant/` | A3 | 量化单元测试 |
| `backend/tests/api|unit|integration/` | A4 | API / provider / DB 测试 |
| `frontend/` | A5（+A6 评审） | React 应用 |
| `deployment/`, `docker-compose.yml`, `Dockerfile`, `Makefile`, `scripts/` | A7 | 部署 |
| `docs/OPEN_SOURCE*`, `docs/DATA*` | A1 / A2 | 调研文档 |
| `docs/DESIGN_SYSTEM.md`, `docs/UX_SPEC.md` | A6 | 设计文档 |
| `docs/QA_REPORT.md`, `BUG_TRACKER.md`, `ACCEPTANCE_REPORT.md`, `tests/qa/` | A8 | 审计 |
| `docs/ARCHITECTURE.md`, `API_SPEC.md`, `AGENT_TASK_BOARD.md`, `ADR/`, `PROJECT_STATUS.md`, `INTEGRATION_LOG.md` | A0 | 治理 |

规则：任何人不得编辑自己归属之外的文件。跨切面变更 ⇒ 向负责人或 A0 提出申请。

## 3. 数据流

1. **provider 层**把每条上游行情归一化为携带完整溯源信息（provider、周期、状态、is_simulated、is_aggregated、时间戳、许可）的 `Quote` / `CandleSeries` 对象。
2. **ProviderManager**（A4）按 `DATA_MODE` 与品种能力选择 provider，应用超时/重试/退避，把归一化后的行写入 DB，并记录 `data_quality_logs`。
3. **服务层**从 DB/缓存读取，绝不直接读取 provider 专属的响应结构。
4. **量化层**为纯函数：`DataFrame 进 → DataFrame/dict 出`，无网络、无 DB。因此可用固定样本做单元测试，在 demo 与 live 模式下完全一致（仅输入不同）。
5. **API 层**把一切包裹进标准统一响应包，并标注 `meta.status`。
6. **前端**只消费 `/api/v1` + WS。绝不与上游行情厂商直接通信，也绝不持有 API Key。

## 4. 数据状态模型

`LIVE > DELAYED > EOD > REFERENCE > HISTORICAL` 为真实数据状态；`SIMULATED` 仅限 demo；
`UNAVAILABLE` 表示“无可用的诚实数据”。派生/聚合序列继承最弱的输入状态并置 `is_aggregated=true`。见 `docs/API_SPEC.md §5`。

## 5. 存储

`instruments, data_providers, market_quotes, market_candles, currency_strength, correlation_results,
volatility_results, technical_indicators, macro_series, macro_observations, cot_positions,
watchlists, watchlist_items, workspaces, workspace_layouts, system_settings, data_quality_logs`
——定义于 `backend/app/db/models.py`，文档见 `docs/DATABASE_SCHEMA.md`。
默认 SQLite WAL 模式；`DATABASE_URL` 无需改代码即可切换到 PostgreSQL。

## 6. 运行模式

| 模式 | `DATA_MODE` | 使用的 provider | 界面 |
|---|---|---|---|
| Demo（默认） | `demo` | 仅 DemoProvider | 每页顶部红色 "SIMULATED DATA" 横幅 |
| Live-public | `live` | Frankfurter（REFERENCE）、CFTC（可达时） | 各 widget 显示状态徽章；DXY/XAUUSD 为 `UNAVAILABLE` |
| Live-keyed | `live` + keys | + TwelveData / FRED | 徽章按需升级为 `DELAYED`/`EOD` |

## 7. 故障隔离

每次 provider 调用都包裹超时（默认 10 秒）、有界重试（指数退避）以及类似熔断器的健康标志。一个 provider 故障仅把其自身的 widget 降级为
`UNAVAILABLE`；页面其余部分继续工作。前端渲染四个明确状态：loading / empty / error / unavailable。

## 8. V1.0 非目标

多租户认证、消息队列、微服务、ML 预测、自动交易、策略回测平台。接口预留可扩展性（`providers/`、`instruments.kind`、保留品种）。
