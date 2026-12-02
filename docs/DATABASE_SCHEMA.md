# 数据库表结构 — FX Intelligence Terminal V1.0

负责人：A4。状态：与 `backend/app/db/models.py`（SQLAlchemy 2.0 ORM）保持一致。

所有时间戳（timestamp）均为 **UTC**。JSON 列采用可移植的 SQLAlchemy `JSON` 类型，使同一套
schema 无需改动代码即可在 SQLite（默认）与 PostgreSQL 上运行。应用代码中不使用原生 SQL 或
SQLite 专有函数。

- 默认连接串：`DATABASE_URL=sqlite:///./data/fx.db`（WAL 模式，`foreign_keys=ON`）。
- PostgreSQL：设置 `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/fx`；引擎、
  会话工厂与模型均由连接串驱动（ADR-0002）。
- 全新数据库：启动时执行 `Base.metadata.create_all()`；种子数据（seed）幂等。

## 约定

| Python 类型 | SQLite 存储 | PostgreSQL 存储 |
|---|---|---|
| `String(n)` | `VARCHAR(n)` | `VARCHAR(n)` |
| `Integer` | `INTEGER` | `INTEGER` |
| `Float` | `REAL` | `DOUBLE PRECISION` |
| `Boolean` | `INTEGER` (0/1) | `BOOLEAN` |
| `DateTime(timezone=True)` | ISO-8601 UTC 文本 | `TIMESTAMPTZ` |
| `JSON` | `JSON`（文本） | `JSON` |

`NULL` 成交量表示“该数据源无真实成交量”——绝不使用合成值（ADR-0003 §8）。

---

## 1. `instruments`

静态品种注册表。种子数据包含 28 个标准外汇货币对、`DXY`、`XAUUSD`，以及六个预留扩展品种
（`US10Y US02Y SPX NASDAQ WTI BTCUSD`，禁用状态）。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `symbol` | String(32) | **主键（PK）** |
| `kind` | String(16) | `forex` / `metal` / `index` / `extended` |
| `base` | String(8) | 可空（nullable） |
| `quote` | String(8) | 可空（nullable） |
| `display_name` | String(64) | |
| `enabled` | Boolean | 默认 `true` |
| `canonical` | Boolean | 默认 `true` |
| `sort_order` | Integer | 默认 `0` |
| `created_at` | DateTime(tz) | |

## 2. `data_providers`

数据源注册表 / 最近一次已知健康状态与能力快照。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `name` | String(32) | **主键（PK）** |
| `display_name` | String(128) | |
| `status` | String(16) | 封闭状态枚举 |
| `requires_api_key` | Boolean | 默认 `false` |
| `enabled` | Boolean | 默认 `true` |
| `capabilities` | JSON | `{timeframes, native_timeframes, aggregated_timeframes, symbols, realtime, volume}` |
| `limitations` | JSON | 字符串列表 |
| `license_note` | String(256) | 可空（nullable） |
| `last_check` | DateTime(tz) | 可空（nullable） |
| `last_error` | String(512) | 可空（nullable） |

## 3. `market_quotes`

按 `(symbol, timeframe, provider)` 维度保存的最新快照。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `symbol` | String(32) | 索引（index） |
| `timeframe` | String(8) | |
| `provider` | String(32) | |
| `bid` | Float | 可空（nullable） |
| `ask` | Float | 可空（nullable） |
| `mid` | Float | 可空（nullable） |
| `price` | Float | 可空（nullable） |
| `change` | Float | 可空（nullable） |
| `change_pct` | Float | 可空（nullable） |
| `price_type` | String(16) | 默认 `mid` |
| `status` | String(16) | |
| `is_simulated` | Boolean | 默认 `false` |
| `is_aggregated` | Boolean | 默认 `false` |
| `source_timestamp` | String(32) | 可空（nullable） |
| `received_timestamp` | DateTime(tz) | |
| `note` | String(512) | 可空（nullable） |

**唯一约束（Unique）：** `(symbol, timeframe, provider)`。

## 4. `market_candles`

OHLCV K 线历史。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `symbol` | String(32) | 索引（index） |
| `timeframe` | String(8) | 索引（index） |
| `provider` | String(32) | |
| `ts` | DateTime(tz) | 索引（index），K 线分桶时间（UTC） |
| `open` | Float | |
| `high` | Float | |
| `low` | Float | |
| `close` | Float | |
| `volume` | Float | 可空（nullable，绝无合成值） |
| `status` | String(16) | |
| `is_simulated` | Boolean | 默认 `false` |
| `is_aggregated` | Boolean | 默认 `false` |
| `aggregated_from` | String(8) | 可空（nullable），例如 `1D` |
| `source_timestamp` | String(32) | 可空（nullable） |
| `received_timestamp` | DateTime(tz) | |

**唯一约束（Unique）：** `(symbol, timeframe, provider, ts)`。

## 5. `currency_strength`

最新 WLS 强度快照；每个币种在每个 `(timeframe, as_of)` 下占一行。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `timeframe` | String(8) | 索引（index） |
| `as_of` | DateTime(tz) | 索引（index） |
| `currency` | String(8) | |
| `strength` | Float | |
| `rank` | Integer | 横截面排名，1 = 最强 |
| `change` | Float | 相对上一求解时间戳 |
| `confidence` | Float | 0..1 |
| `sample_size` | Integer | |
| `quality` | String(16) | `OK` / `LOW` / `INSUFFICIENT` |
| `constraint_sum` | Float | `Σ S = 0`，绝对值 `< 1e-9` |
| `pairs_used` | Integer | |
| `provider` | String(32) | |
| `status` | String(16) | |
| `updated_at` | DateTime(tz) | |

## 6. `correlation_results`

基于对数收益率的滚动窗口相关系数矩阵。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `symbols` | JSON | 有序符号列表 |
| `window` | Integer | 10..500 |
| `method` | String(16) | `pearson` / `spearman` |
| `timeframe` | String(8) | |
| `matrix` | JSON | 方阵；对角线为 `1.0`；重叠样本 < 30 处为 `null` |
| `sample_size` | Integer | |
| `as_of` | DateTime(tz) | |
| `provider` | String(32) | |
| `status` | String(16) | |
| `created_at` | DateTime(tz) | |

## 7. `volatility_results`

按品种保存的 ATR / 历史波动率快照。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `symbol` | String(32) | 索引（index） |
| `timeframe` | String(8) | |
| `window` | Integer | |
| `atr` | Float | 可空（nullable），Wilder ATR(14) |
| `atr_pct` | Float | 可空（nullable），占收盘价百分比 |
| `hv_annualized` | Float | 可空（nullable），年化对数收益率标准差 |
| `hv_percentile` | Float | 可空（nullable），在自身历史中的分位排名 |
| `rank` | Integer | 可空（nullable），横截面排名，1 = 波动率最低 |
| `change` | Float | 可空（nullable），相对上一根 K 线的 ATR 变化 |
| `sample_size` | Integer | |
| `as_of` | DateTime(tz) | |
| `provider` | String(32) | |
| `status` | String(16) | |
| `created_at` | DateTime(tz) | |

## 8. `technical_indicators`

按 `(symbol, timeframe, indicator)` 维度保存的计算后指标序列。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `symbol` | String(32) | 索引（index） |
| `timeframe` | String(8) | |
| `indicator` | String(16) | `ema20/ema50/ema100/ema200/sma20/sma50/sma200/rsi/macd/atr/bb` |
| `series` | JSON | 指标形态载荷（线序列，或 `{middle,upper,lower}` / `{macd,signal,hist}`） |
| `computed_at` | DateTime(tz) | |
| `provider` | String(32) | |
| `status` | String(16) | |

**唯一约束（Unique）：** `(symbol, timeframe, indicator)`。

## 9. `macro_series`

宏观序列注册表（FRED 支撑）。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `series_id` | String(32) | **主键（PK）** |
| `name` | String(128) | |
| `country` | String(8) | 可空（nullable） |
| `frequency` | String(8) | 可空（nullable），`D`/`M`/`Q` |
| `unit` | String(32) | 可空（nullable） |
| `source` | String(16) | 默认 `FRED` |
| `status` | String(16) | 默认 `UNAVAILABLE` |
| `requires_api_key` | Boolean | 默认 `true` |
| `last_observation_date` | String(16) | 可空（nullable） |
| `last_release_date` | String(16) | 可空（nullable）（与观测日期分开保存） |
| `note` | String(256) | 可空（nullable） |

## 10. `macro_observations`

单条宏观观测值。观测日期与发布日期为两个独立字段（ADR-0005 §5）。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `series_id` | String(32) | **外键（FK）** → `macro_series.series_id`，`ON DELETE CASCADE` |
| `date` | String(16) | 观测日期 |
| `value` | Float | |
| `release_date` | String(16) | 可空（nullable），发布日期 |
| `is_revised` | Boolean | 默认 `false` |

**唯一约束（Unique）：** `(series_id, date)`。

## 11. `cot_positions`

按报告周与币种保存的 CFTC 交易者持仓承诺（Commitments of Traders）快照。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `report_date` | String(16) | 索引（index） |
| `release_date` | String(16) | 可空（nullable） |
| `currency` | String(8) | |
| `commercial_long` | Integer | 默认 `0` |
| `commercial_short` | Integer | 默认 `0` |
| `commercial_net` | Integer | 默认 `0` |
| `noncommercial_long` | Integer | 默认 `0` |
| `noncommercial_short` | Integer | 默认 `0` |
| `noncommercial_net` | Integer | 默认 `0` |
| `nonreportable_long` | Integer | 默认 `0` |
| `nonreportable_short` | Integer | 默认 `0` |
| `net_change_wow` | Integer | 可空（nullable） |
| `net_percentile` | Float | 可空（nullable） |
| `source` | String(16) | 默认 `CFTC` |
| `status` | String(16) | 默认 `UNAVAILABLE` |

**唯一约束（Unique）：** `(report_date, currency)`。

## 12. `watchlists`

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `name` | String(64) | |
| `is_default` | Boolean | 默认 `false` |
| `created_at` | DateTime(tz) | |
| `updated_at` | DateTime(tz) | |

## 13. `watchlist_items`

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `watchlist_id` | Integer | **外键（FK）** → `watchlists.id`，`ON DELETE CASCADE` |
| `symbol` | String(32) | |
| `sort_order` | Integer | 默认 `0` |
| `added_at` | DateTime(tz) | |

**唯一约束（Unique）：** `(watchlist_id, symbol)`。

## 14. `workspaces`

已保存的终端布局。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | String(32) | **主键（PK）**，`ws_<hex>` |
| `name` | String(64) | |
| `layout_mode` | String(16) | `terminal` / `modern` |
| `layout_json` | JSON | 不透明组件布局 |
| `is_default` | Boolean | 默认 `false` |
| `created_at` | DateTime(tz) | |
| `updated_at` | DateTime(tz) | |

## 15. `workspace_layouts`

归属于某工作区的命名已存布局。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `workspace_id` | String(32) | **外键（FK）** → `workspaces.id`，`ON DELETE CASCADE` |
| `layout_name` | String(64) | |
| `layout_json` | JSON | |

**唯一约束（Unique）：** `(workspace_id, layout_name)`。

## 16. `system_settings`

键值型应用设置。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `key` | String(64) | **主键（PK）** |
| `value_json` | JSON | |
| `updated_at` | DateTime(tz) | |

## 17. `data_quality_logs`

采集（ingest）/ 数据源失败日志。失败记录在此处，绝不拖垮服务（ARCHITECTURE §7）。

| 列（Column） | 类型（Type） | 约束（Constraints） |
|---|---|---|
| `id` | Integer | **主键（PK）**，自增（autoincrement） |
| `level` | String(16) | `INFO` / `WARNING` / `ERROR` |
| `provider` | String(32) | 可空（nullable） |
| `symbol` | String(32) | 可空（nullable） |
| `timeframe` | String(8) | 可空（nullable） |
| `message` | String(512) | |
| `detail` | JSON | 可空（nullable） |
| `created_at` | DateTime(tz) | 索引（index） |

---

## 索引汇总

- `market_quotes(symbol)`
- `market_candles(symbol)`、`market_candles(timeframe)`、`market_candles(ts)`
- `currency_strength(timeframe)`、`currency_strength(as_of)`
- `volatility_results(symbol)`
- `technical_indicators(symbol)`
- `cot_positions(report_date)`
- `data_quality_logs(created_at)`

## SQLite ↔ PostgreSQL 差异

1. **日志模式（Journal mode）：** SQLite 通过连接事件监听器以 WAL 模式运行
   （`journal_mode=WAL`、`busy_timeout=5000`、`foreign_keys=ON`）。PostgreSQL 无对应设置。
2. **布尔值（Booleans）：** SQLite 存储 0/1；PostgreSQL 使用原生 `BOOLEAN`。ORM 对两者做映射。
3. **时间戳（Timestamps）：** 应用层在持久化前将所有值归一化为 UTC。
   SQLite 无原生 `TIMESTAMPTZ`；值以 ISO-8601 UTC 字符串写入。
4. **JSON：** 使用可移植的 SQLAlchemy `JSON` 类型；查询中不出现 SQLite JSON 函数。
   在 PostgreSQL 上映射为原生 `JSON`。
5. **外键（Foreign keys）：** SQLite 除非开启 `PRAGMA foreign_keys=ON` 否则不强制外键；监听器
   已开启该选项。PostgreSQL 默认强制外键。
6. **并发（Concurrency）：** SQLite 为单写入者；采集任务在单个 APScheduler 作业中串行化
   （ADR-0002）。PostgreSQL 原生支持并发写入者。

## 迁移（Migrations）

- 全新安装：启动时 `create_all()` 创建全部 17 张表并执行幂等种子数据。
- V1.0 之后的 schema 演进应使用 **Alembic** 管理（由 ORM 模型自动生成迁移脚本）。不要在生产
  环境手工编辑表定义；每次变更新增一个修订版本（revision）。
- 种子数据（品种、默认观察列表、两套默认工作区）在启动时对账，重启后绝不重复。
