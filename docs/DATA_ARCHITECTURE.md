# FX Intelligence Terminal V1.0 — 数据架构（DATA ARCHITECTURE）

> Owner: A2（数据架构师）. Status: Working draft for V1.0.
> 对齐基准: `docs/API_SPEC.md`（FROZEN）、`docs/ARCHITECTURE.md`、`docs/ADR/0003-data-honesty-and-provider-abstraction.md`、`backend/app/db/models.py`。
> 最高约束: 数据诚信（ADR-0003）。任何派生/聚合/演示数据必须显式标记；缺口以 `UNAVAILABLE` 诚实暴露，禁止插值、禁止合成冒充。

## 1. 总体分层

```
┌──────────────────────────────────────────────────────────────────────┐
│ API 层 (api/)            信封封装、meta.status、错误码、边界校验        │
├──────────────────────────────────────────────────────────────────────┤
│ 服务层 (services/)        QuoteService / AnalysisService / MacroService │
│                          Scheduler（定时回填、增量刷新、健康巡检）       │
├──────────────────────────────────────────────────────────────────────┤
│ 分析层 (quant/)          纯函数：强度 / 相关性 / 波动率 / 指标；无 I/O   │
├──────────────────────────────────────────────────────────────────────┤
│ 缓存层                   进程内 TTL 缓存（按 symbol+timeframe+provider） │
├──────────────────────────────────────────────────────────────────────┤
│ 归一化层                 上游响应 → Quote / CandleSeries / Observation  │
│                          统一 Provenance、单位、精度、时区、枚举          │
├──────────────────────────────────────────────────────────────────────┤
│ Provider 抽象层 (providers/)  BaseProvider + 各实现 + ProviderManager   │
├──────────────────────────────────────────────────────────────────────┤
│ 上游馈源                 Frankfurter / CFTC / FRED / TwelveData / Demo │
└──────────────────────────────────────────────────────────────────────┘
        ▼ SQLAlchemy（SQLite WAL 默认 / PostgreSQL 可切换）
   market_quotes · market_candles · macro_observations · cot_positions ·
   currency_strength · correlation_results · volatility_results ·
   technical_indicators · data_quality_logs …（见 models.py，共 17 表）
```

职责边界:
- Provider 层只负责"取数 + 归一化 + 打标"，不做业务计算；
- 服务层只读归一化后的 DB/缓存，不感知上游响应结构；
- 分析层纯函数，输入退化（样本不足、质量降级）时返回 `quality`/`sample_size`，不静默升级数据状态；
- API 层是诚信规则的最后一道边界（API_SPEC §5）。

## 2. Provider 抽象层设计

### 2.1 接口契约（`BaseProvider`）

所有 Provider 实现以下方法；方法签名以返回归一化对象为准，上游原始响应不得外泄到服务层。

| 方法 | 入参 | 返回 | 说明 |
|---|---|---|---|
| `get_symbols()` | — | `list[InstrumentRef]` | 本 Provider 可覆盖的品种清单与 kind/base/quote |
| `get_quote(symbol)` | symbol | `Quote \| None`（带 Provenance） | 最新单点参考/报价；无数据返回 `None`，由 Manager 置 `UNAVAILABLE` |
| `get_quotes(symbols)` | list[symbol] | `list[Quote]` | 批量；不可用品种省略并记入 warnings，不抛整批失败 |
| `get_candles(symbol, timeframe, limit, start=None, end=None)` | symbol, timeframe, limit, 区间 | `CandleSeries \| None` | 周期必须在能力矩阵内；不支持 ⇒ 抛 `UNSUPPORTED_TIMEFRAME`，**不返回插值数据** |
| `get_historical_data(symbol, timeframe, start, end)` | 区间 | `CandleSeries \| None` | 回填专用；按水位线增量拉取 |
| `health_check()` | — | `ProviderHealth` | `healthy / last_check / last_error / data_status / capabilities` |

Provider 必须在构造时声明静态元数据: `name`、`display_name`、`requires_api_key`、`enabled`、`license_note`、`limitations`。

### 2.2 Provenance 必带字段（与 API_SPEC §2.1 一一对应）

每个 Quote / CandleSeries / 分析行都必须携带:

| 字段 | 规则 |
|---|---|
| `symbol` | 规范品种代码（28 对规范方向，无反向重复；DXY/XAUUSD 单独登记） |
| `provider` | 上游 Provider 标识；组合载荷为 `"mixed"` |
| `timeframe` | `1m 5m 15m 30m 1h 4h 1D 1W` 之一；聚合周期记录派生来源 |
| `price_type` | `mid` / `bid` / `ask`；单值源恒为 `mid`，`bid=ask=null` |
| `status` | 封闭枚举 `LIVE \| DELAYED \| EOD \| REFERENCE \| HISTORICAL \| SIMULATED \| UNAVAILABLE` |
| `is_simulated` | 仅 DemoProvider 为 `true`；live 响应中出现即违规 |
| `is_aggregated` | 由更低周期真实 K 线聚合 ⇒ `true`；并填 `aggregated_from` |
| `aggregated_from` | 如 `"1D"`；原生周期为 `null` |
| `source_timestamp` | 上游原始时间戳（日度源为参考日 `YYYY-MM-DD`） |
| `received_timestamp` | 本系统收到时刻，ISO-8601 UTC |
| `ohlc_construction` | `flat`（单值源 OHLC 同值）/ `ohlc`（真实四价）；`flat` 必须带 warning |
| `license` | 授权与署名要求；未知写 `UNKNOWN`，禁止写"可商用" |
| `note` | 人类可读降级说明（如 "ECB daily reference rate, not a real-time quote"） |

### 2.3 能力矩阵（native vs aggregated）

Provider 向 Manager 与 API 暴露二维矩阵: 品种 × 周期，区分:

- `native_timeframes`: 上游原生提供的周期；
- `aggregated_timeframes`: 由完整真实低周期聚合得到的周期，`is_aggregated=true`；
- `realtime`: 是否存在可验证实时流；
- `volume`: 上游是否提供真实成交量（无则 `v=null`，禁止合成量）。

示例（Frankfurter，与 API_SPEC §providers/status 一致）:

```json
{
  "timeframes": ["1D", "1W"],
  "native_timeframes": ["1D"],
  "aggregated_timeframes": ["1W"],
  "symbols": ["EURUSD", "EURGBP"],
  "realtime": false,
  "volume": false
}
```

矩阵规则:
1. 聚合只允许从**完整真实**的低周期 K 线向上聚合；缺口未补齐的桶不生成；
2. 派生序列继承最弱输入状态（如 `REFERENCE` 输入 ⇒ 聚合结果仍 `REFERENCE`）；
3. 无 Key / 未启用的 Provider，矩阵置空，对应品种 `UNAVAILABLE`；
4. 能力矩阵是前端禁用不支持周期的唯一依据（API_SPEC §market/instruments）。

### 2.4 Provider 注册表与模式路由

- `ProviderManager` 按 `DATA_MODE` 与品种能力选择 Provider:
  - `demo`: 仅 `DemoProvider`；
  - `live`: 真实 Provider 按优先级链回退（首选 → 备选 → `UNAVAILABLE`）；
  - 每个品种独立选择，单源失败不影响其他品种。
- 环境变量/设置: `FRANKFURTER_BASE_URL`、`FRED_API_KEY`、`TWELVE_DATA_API_KEY`、`DATA_MODE`；Key 缺失的 Provider 自动置 `enabled=false` 并在 `/providers/status` 说明原因。

## 3. 数据流与失败降级

### 3.1 链路

```
上游 HTTP/WS
  → Provider 取数（超时/重试/熔断，见 §3.2）
  → 归一化（字段映射、单位、精度、时区、Provenance 打标）
  → 数据质量校验（§4），不合格记录 data_quality_logs 并隔离
  → 缓存写入（TTL，§3.3）
  → 落库（唯一键 upsert，§5）
  → 服务层/分析层读取（DB + 缓存）
  → API 信封封装 + meta.status 汇总
```

### 3.2 失败降级策略（每个 Provider 调用独立包装）

| 环节 | 策略 |
|---|---|
| 超时 | 单次调用超时 **10 s**（可按 Provider 配置；宏观周度源可放宽，默认 10 s） |
| 重试 | 最多 **1 次**重试；指数退避（如 250 ms → 500 ms，抖动）；4xx/401/403 不重试（授权/参数错误重试无意义） |
| 熔断 | 连续失败达到阈值（默认 3 次）置 `circuit_open`，冷却期内直接走 `UNAVAILABLE`；后台健康巡检半开放探测；`last_error` 写入 Provider 状态 |
| 隔离 | 单 Provider 失败仅降级自身品种/部件；其他源、其他品种与页面其余部件正常工作（ARCHITECTURE §7） |
| 空结果 | 上游返回空序列 ⇒ `INSUFFICIENT_DATA` 语义；列表视图省略该品种并写入 `meta.warnings`；不抛 500 |
| 解析失败 | 记录原始响应摘要到 `data_quality_logs`（不含敏感凭证），返回 `UNAVAILABLE` |
| 状态诚实性 | 任何失败路径不得把旧缓存/演示数据包装成新的真实数据；缓存过期标注旧数据时间戳 |

### 3.3 缓存（TTL）

| 数据类别 | 默认 TTL | 说明 |
|---|---|---|
| 单点报价（REFERENCE 日度源） | 15 min | 日度源日内不变；TTL 内复用，`source_timestamp` 保留上游日期 |
| 日度 K 线 / 周线 | 60 min | 收盘后回填；跨日由调度器刷新 |
| 宏观观测 | 6 h | 低频率发布；发布日附近缩短 TTL |
| COT 周度持仓 | 12 h | 周度更新；周五发布窗口后主动刷新 |
| 分析结果（强度/相关/波动率/指标） | 与输入数据 TTL 联动；输入更新即失效 | 结果缓存记录输入 `as_of` 与 `sample_size` |

缓存键: `(provider, symbol, timeframe, params_hash)`；缓存项携带 Provenance，禁止跨源复用同一缓存键。

### 3.4 调度器（Scheduler）

- 启动时: 健康巡检全部启用 Provider；回填历史窗口（§5.2）。
- 周期任务: 报价刷新（按 WS_PUSH_INTERVAL 节奏的拉取轮询）、日度 K 线增量、宏观观测增量、COT 周度解析、Provider 健康巡检。
- 任务幂等: 落库按唯一键 upsert；重复执行不产生重复行。
- 任务失败: 记录日志与质量表，不中断其他任务。

## 4. 时区与时间对齐

1. **全部内部时间戳使用 UTC**，ISO-8601 带 `Z`；DB `DateTime(timezone=True)`。
2. **ECB 定盘日 vs UTC 日界**:
   - Frankfurter 响应 `date` 为 ECB 参考日（工作日定盘，约 16:00 CET），不是成交时刻；
   - 日度 K 线 `ts` 按参考日的 UTC 日期存储（日界以参考日为准，不按 CET 时刻切日）；
   - `source_timestamp` 保留上游原始日期；`received_timestamp` 记 UTC 收到时刻；两者不得互相覆盖。
3. **周线聚合**:
   - 使用 **ISO 周**（周一至周日，UTC 日历周）；
   - 一个周桶只有在覆盖的交易日**完整**（该周应有 ECB 工作日均已到齐，或最后一日已收盘）时才生成；未完整周不写周线；
   - 周线 OHLC: O=周内首个完整日开盘，H=周内最高，L=周内最低，C=周内最后日收盘；`is_aggregated=true, aggregated_from="1D"`；
   - 节假日/缺口导致的缺日保留缺口，**不插值补齐**。
4. 宏观/COT 的观察日与发布日分字段（`date`/`release_date`、`report_date`/`release_date`），周度 COT 报告日为周二持仓日、发布日为周五，分别存储。
5. 跨源对齐: 分析引擎按品种自身交易日历对齐；不同频率（D/M/Q）不做日内混合；对齐失败在结果 `quality` 中降级说明。

## 5. 数据质量检查清单

归一化后、落库前逐条校验；违例写入 `data_quality_logs`（level/provider/symbol/timeframe/message/detail），违例行隔离不进入分析层。

### 5.1 时间维度

- **时间戳单调**: 同一序列内 `ts` 严格递增；乱序行拒绝并记录。
- **重复行**: 按唯一键（§6.1）检测；重复值 upsert 覆盖，重复冲突记入日志。
- **未来数据泄漏**: `source_timestamp` 不得晚于 `received_timestamp` 对应的 UTC 当前时刻；回填历史不得引用"未来"修订值冒充当时口径（需要 vintage 时显式取历史口径）。
- **周期合法性**: `timeframe` 必须在能力矩阵内；桶间隔与周期一致（日度 1 个日历日、周度 ISO 周）。

### 5.2 价格维度

- **OHLC 关系**: `high ≥ max(open, close)`、`low ≤ min(open, close)`、`high ≥ low`；违反 ⇒ 拒绝该行。
- **单值源构造**: ECB 类单值源 OHLC 同值，`ohlc_construction="flat"`，带 warning；不得伪造高低价。
- **跳变阈值**: 单周期收益率超过品种阈值（默认 FX 日度 5%，JPY 对同口径；阈值可配置）触发复核标记，不自动剔除，记录 `detail`。
- **精度规则**: 价格按品种报价精度存储（FX 5 位；JPY 对 3 位；见 `DATA_DICTIONARY.md`）；不做四舍五入冒充更高精度。
- **成交量**: 上游无成交量 ⇒ `volume=null`；禁止用价格波动/派生值造量。

### 5.3 来源与状态维度

- **来源混用**: 一个序列内不得拼接不同 Provider 的价格；跨源回退必须切换整条序列并更新 Provenance。
- **状态混用**: 聚合/派生序列继承最弱输入状态；`SIMULATED` 行不得与真实行混入同一序列；`UNAVAILABLE` 不写价格行。
- **品种合法性**: symbol 必须在 instruments 登记；未登记品种 ⇒ `INVALID_SYMBOL`。
- **授权标记**: `license` 未知 ⇒ 写 `UNKNOWN`；任何行不得携带未经核实的"商用授权"标记。

## 6. 存储策略

### 6.1 唯一键与表对应（对齐 models.py）

| 表 | 唯一键 | 说明 |
|---|---|---|
| `market_candles` | `(symbol, timeframe, provider, ts)` | `uq_candle_symbol_tf_provider_ts`；同品种同周期允许保留不同 Provider 行，分析时按选定 Provider 读取 |
| `market_quotes` | `(symbol, timeframe, provider)` | 最新快照；更新覆盖；历史报价不进此表 |
| `macro_observations` | `(series_id, date)` | `uq_obs_series_date`；修订值按 vintage/`is_revised` 管理 |
| `cot_positions` | `(report_date, currency)` | `uq_cot_report_currency`；周度快照 |
| `technical_indicators` | `(symbol, timeframe, indicator)` | 最新计算结果；`series` 为 JSON |
| `currency_strength` | 时间序记录（`timeframe, as_of, currency`） | 每次计算留快照，便于回溯 |

### 6.2 历史回填窗口

- 首次启动回填: 日度 K 线默认 **前 365 个日历日**；周线由已回填完整日度聚合；宏观序列按系列可得长度回填近期 **5 年**；COT 回填近期 **13 周**（批量文本可得范围）。
- 回填窗口为 V1.0 默认值，可由配置覆盖；窗口外需求走按需历史拉取，不预存。
- 回填顺序: 先日度原生，后聚合周期；聚合前校验低周期完整性。

### 6.3 增量更新水位线

- 每个 `(symbol, timeframe, provider)` 记录水位线 `last_ts`（最新已落库桶）；
- 增量拉取从水位线之后开始；重跑时按唯一键 upsert 校正；
- 宏观/COT 水位线按 `release_date`/最新报告周；修订数据回填时更新对应观测并置 `is_revised=true`。

### 6.4 保留策略（V1.0 默认）

- 日度 K 线: 保留 3 年；周线: 保留全部已生成周；盘中周期（如未来解锁）: 保留 90 天；
- 报价快照: 仅最新一份；历史快照不落库；
- 分析结果: 保留最近 90 天快照；
- `data_quality_logs`: 保留 180 天；
- 保留策略由清理任务执行，删除不影响唯一键约束；SQLite WAL 默认，`DATABASE_URL` 可切 PostgreSQL。

## 7. DemoProvider 隔离设计

1. **独立类**: `DemoProvider` 与真实 Provider 同接口实现，但不访问任何上游网络；注册名固定 `demo`。
2. **固定种子与确定性**: 随机序列由固定 seed 派生（如种子来自品种名哈希 + 周期）；同一种子、同一区间两次生成结果一致，便于测试复现。
3. **显式标记**: 所有产出 `is_simulated=true`、`status=SIMULATED`、`provider="demo"`；`license="SIMULATED — not market data"`；`note` 注明演示用途。
4. **live 排除**: `DATA_MODE=live` 下 Manager 不注册、不调用 DemoProvider；API 边界校验: live 响应中出现 `is_simulated=true` 行即视为缺陷（ADR-0003 §7）。
5. **形态一致**: Demo 生成的品种、周期、字段结构与真实接口一致，前端四状态（loading/empty/error/unavailable）与横幅逻辑可在 demo 模式完整走通；但 Demo 不伪造成交量、不伪造 bid/ask。
6. **数据范围**: Demo 仅覆盖已登记品种；DXY/XAUUSD 在 demo 下也以明确演示形态呈现并标注，不伪装成真实行情源。

## 8. 扩展预留（V1.0 不实现）

- 实时 WebSocket 上游接入: Provider 接口预留流式方法位；V1.0 以轮询快照 + 内部 WS 推送（/ws/market, /ws/dashboard）对外。
- 非美宏观、多源备用链、付费行情档: 注册表与能力矩阵已留位，按 `DATA_SOURCE_AUDIT.md` §6.2 解锁清单逐步接入。
- 多租户/分布式缓存/消息队列: 非 V1.0 目标（ARCHITECTURE §8）。
