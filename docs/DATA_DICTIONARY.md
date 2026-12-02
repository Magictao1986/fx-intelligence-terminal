# FX Intelligence Terminal V1.0 — 数据字典（DATA DICTIONARY）

> Owner: A2（数据架构师）. Status: Working draft for V1.0.
> 对齐基准: `docs/API_SPEC.md`（FROZEN）。字段名、枚举取值与该文件**一一对应**；DB 表字段对齐 `backend/app/db/models.py`。
> 约定: 所有时间戳内部存储 UTC，对外输出 ISO-8601（`Z` 后缀）；`null` 表示"上游未提供/不可得"，不得用 0 或派生值顶替。

## 1. 全局精度与单位规则

| 类别 | 规则 |
|---|---|
| 非 JPY 外汇价格 | 报价精度 **5 位小数**（如 `1.09070`）；存储为 Float，展示层按品种精度格式化 |
| JPY 对（EURJPY/GBPJPY/USDJPY/AUDJPY/NZDJPY/CADJPY/CHFJPY） | 报价精度 **3 位小数**（如 `174.370`） |
| 贵金属/指数 | V1.0 无真实馈源；解锁后按供应商精度登记，字典补充 |
| 收益率/波动率 | `atr_pct`、`hv_annualized`、`hv_percentile`、`change_pct` 单位为 **%**；`hv_annualized` 为年化小数口径（展示转 %） |
| 货币强度 | `strength` 为对数回报无量纲量；`confidence` ∈ [0,1]；`constraint_sum` 绝对值 `< 1e-9` |
| COT 持仓 | 整数手数（contracts）；`net_change_wow` 为周度差分（手数）；`net_percentile` ∈ [0,100]，无量纲分位 |
| 宏观观测 | 按序列 `unit` 存储（指数 / 十亿美元 / 千人 / %）；`value` 为 Float |
| 成交量 | 上游不提供 ⇒ `volume=null`；禁止合成 |

## 2. Provenance（溯源对象，API_SPEC §2.1）

每个 quote / candle 序列 / 分析行均携带；DB 中拆为对应列。

| 字段 | 类型 | 枚举 / 格式 | 单位 | 说明 | 示例 |
|---|---|---|---|---|---|
| `symbol` | string(32) | 见 §3.1 品种清单 | — | 规范品种代码 | `"EURUSD"` |
| `provider` | string(32) | `frankfurter` / `fred` / `cftc` / `twelvedata` / `demo` / `mixed` | — | 产出该载荷的源；组合载荷 `"mixed"` | `"frankfurter"` |
| `timeframe` | string(8) | `1m,5m,15m,30m,1h,4h,1D,1W` | — | 周期；聚合周期填 `aggregated_from` | `"1D"` |
| `price_type` | string(16) | `mid` / `bid` / `ask` | — | 价格类型；单值源恒 `mid` | `"mid"` |
| `status` | string(16) | `LIVE, DELAYED, EOD, REFERENCE, HISTORICAL, SIMULATED, UNAVAILABLE` | — | 封闭状态枚举；见 §3.2 | `"REFERENCE"` |
| `is_simulated` | bool | `true` / `false` | — | 仅 DemoProvider 为 `true`；live 响应中禁止出现 | `false` |
| `is_aggregated` | bool | `true` / `false` | — | 是否由低周期真实 K 线聚合 | `false` |
| `aggregated_from` | string(8) \| null | 周期代码或 `null` | — | 聚合来源周期；原生周期 `null` | `null` |
| `source_timestamp` | string(32) \| null | ISO-8601 或 `YYYY-MM-DD` | 上游原始时间 | 上游时间戳；日度源为参考日 | `"2026-12-01"` |
| `received_timestamp` | datetime | ISO-8601 UTC | — | 本系统收到时刻 | `"2026-12-02T03:00:00Z"` |
| `ohlc_construction` | string(16) | `flat` / `ohlc` | — | `flat`=单值源 OHLC 同值（带 warning）；`ohlc`=真实四价 | `"flat"` |
| `license` | string | 自由文本；未知 `UNKNOWN` | — | 授权与署名要求；禁止写未核实的"可商用" | `"ECB reference rates — attribution required"` |
| `note` | string(512) \| null | 自由文本 | — | 人类可读降级/口径说明 | `"ECB daily reference rate, not a real-time quote"` |

### 2.1 状态枚举语义（§3.2 闭合表）

| 状态 | 含义 | 典型来源 |
|---|---|---|
| `LIVE` | 可验证实时流报价 | 已签约实时馈源（V1.0 无） |
| `DELAYED` | 供应商明确标注延迟行情 | 付费延迟档 |
| `EOD` | 收盘后日度定稿数据 | 付费日度档 |
| `REFERENCE` | 官方参考汇率/定盘价，非可成交价格 | Frankfurter / ECB |
| `HISTORICAL` | 历史回填观测 | 历史区间拉取 |
| `SIMULATED` | 演示生成，非市场数据 | DemoProvider |
| `UNAVAILABLE` | 无诚实可得的数据 | 无 Key / 无覆盖 / 熔断 |

## 3. 通用领域字段

### 3.1 品种（symbols）

- 外汇 28 对（规范方向，无反向重复）:
  `EURUSD EURGBP EURJPY EURCHF EURCAD EURAUD EURNZD GBPUSD GBPJPY GBPCHF GBPCAD GBPAUD GBPNZD AUDUSD AUDJPY AUDCHF AUDCAD AUDNZD NZDUSD NZDJPY NZDCHF NZDCAD USDJPY USDCHF USDCAD CADJPY CADCHF CHFJPY`
- 跨资产: `DXY`、`XAUUSD`（无馈源时 `UNAVAILABLE`）；预留: `US10Y US02Y SPX NASDAQ WTI BTCUSD`。
- 品种记录字段（`instruments` 表 / `/market/instruments`）:

| 字段 | 类型 | 说明 | 示例 |
|---|---|---|---|
| `symbol` | string(32) | 主键，规范代码 | `"EURUSD"` |
| `kind` | string(16) | `forex` / `index` / `metal` / `crypto` / `macro` | `"forex"` |
| `base` | string(8) \| null | 基准货币 | `"EUR"` |
| `quote` | string(8) \| null | 计价货币 | `"USD"` |
| `display_name` | string(64) | 展示名 | `"EUR/USD"` |
| `enabled` | bool | 是否启用 | `true` |
| `canonical` | bool | 是否规范方向 | `true` |

### 3.2 报价对象（Quote，`/market/quote`、`/market/quotes`、WS quote）

| 字段 | 类型 | 单位/精度 | 说明 | 示例 |
|---|---|---|---|---|
| `symbol` | string(32) | — | 品种 | `"EURUSD"` |
| `price` | float \| null | 5 位 / JPY 3 位 | 成交价/参考价；恒等于 `mid` | `1.0907` |
| `bid` | float \| null | 同上 | 买价；上游未提供 ⇒ `null` | `null` |
| `ask` | float \| null | 同上 | 卖价；上游未提供 ⇒ `null` | `null` |
| `mid` | float \| null | 同上 | 中间价；`price == mid` | `1.0907` |
| `change` | float \| null | 报价币别单位 | 较上一参考日变化绝对值 | `0.0012` |
| `change_pct` | float \| null | % | 较上一参考日变化百分比 | `0.11` |
| `provider` | string(32) | — | 见 Provenance | `"frankfurter"` |
| `timeframe` | string(8) | — | 报价所属周期 | `"1D"` |
| `price_type` | string(16) | `mid/bid/ask` | 价格类型 | `"mid"` |
| `status` | string(16) | 状态枚举 | 该报价状态 | `"REFERENCE"` |
| `is_simulated` | bool | — | 演示标记 | `false` |
| `is_aggregated` | bool | — | 聚合标记 | `false` |
| `source_timestamp` | string(32) \| null | 日期/时间戳 | 上游时刻 | `"2026-12-01"` |
| `received_timestamp` | datetime | UTC | 收到时刻 | `"2026-12-02T03:00:00Z"` |
| `note` | string(512) \| null | — | 口径说明 | `"ECB daily reference rate, not a real-time quote"` |

### 3.3 K 线对象（Candle，`/market/candles`）

序列级字段:

| 字段 | 类型 | 说明 | 示例 |
|---|---|---|---|
| `symbol` | string(32) | 品种 | `"EURUSD"` |
| `timeframe` | string(8) | 周期 | `"1D"` |
| `count` | int | 返回 K 线根数 | `300` |
| `candles` | array | 逐根 K 线，见下表 | — |
| `provenance` | object | §2 Provenance | — |

单根 K 线:

| 字段 | 类型 | 单位/精度 | 说明 | 示例 |
|---|---|---|---|---|
| `t` | string | ISO-8601 / `YYYY-MM-DD` | 桶起点（UTC；日度为参考日） | `"2026-11-28"` |
| `o` | float | 5 位 / JPY 3 位 | 开盘价 | `1.0893` |
| `h` | float | 同上 | 最高价；`flat` 构造下同 `o` | `1.0893` |
| `l` | float | 同上 | 最低价；`flat` 构造下同 `o` | `1.0893` |
| `c` | float | 同上 | 收盘价 | `1.0907` |
| `v` | float \| null | 成交量 | 无真实成交量 ⇒ `null`，禁止合成 | `null` |

约束: `high ≥ max(o,c)`、`low ≤ min(o,c)`、`high ≥ low`；不支持周期 ⇒ 400 `UNSUPPORTED_TIMEFRAME`，不返回插值数据；`limit` 默认 300、最大 2000。

## 4. 分析结果对象字段

### 4.1 货币强度（`/currency-strength`）

| 字段 | 类型 | 单位 | 说明 | 示例 |
|---|---|---|---|---|
| `timeframe` | string(8) | — | 计算周期 | `"1D"` |
| `as_of` | date | UTC 日 | 对齐截止日 | `"2026-12-01"` |
| `method` | string | `wls-log-return` | 计算方法 | `"wls-log-return"` |
| `constraint` | string | — | 归一化约束 | `"sum(S)=0"` |
| `currencies` | array | — | 恰好 8 种货币，见下表 | — |
| `constraint_sum` | float | 无量纲 | 约束残差；`abs < 1e-9` | `0.0` |
| `pairs_used` | int | 对 | 参与计算的货币对数量 | `28` |
| `updated_at` | datetime | UTC | 计算时刻 | `"2026-12-02T03:00:00Z"` |
| `source.provider` | string(32) | — | 输入数据提供方 | `"frankfurter"` |
| `source.status` | string(16) | 状态枚举 | 输入数据状态 | `"REFERENCE"` |

`currencies[]` 元素:

| 字段 | 类型 | 单位 | 说明 | 示例 |
|---|---|---|---|---|
| `currency` | string(8) | — | 货币代码 | `"USD"` |
| `strength` | float | 无量纲 | 强度值（对数回报口径） | `0.0012` |
| `rank` | int | 1..8 | 排名 | `1` |
| `change` | float | 无量纲 | 较上期强度变化 | `0.0003` |
| `confidence` | float | [0,1] | 置信度 | `0.82` |
| `sample_size` | int | 观测数 | 样本量 | `28` |
| `quality` | string(16) | `OK` / 降级标记 | 数据质量 | `"OK"` |

### 4.2 相关性（`/correlation`）

| 字段 | 类型 | 说明 | 示例 |
|---|---|---|---|
| `symbols` | string[2..12] | 品种清单；默认 8 个主要对 | `["EURUSD","GBPUSD"]` |
| `window` | int | 样本窗长，10..500 | `100` |
| `method` | string | `pearson` / `spearman` | `"pearson"` |
| `timeframe` | string(8) | 周期 | `"1D"` |
| `matrix` | float[][] | 相关系数矩阵，对角为 1.0 | `[[1.0,0.62],[0.62,1.0]]` |
| `sample_size` | int | 有效样本数 | `98` |
| `as_of` | datetime | UTC 截止时刻 | `"2026-12-01T00:00:00Z"` |
| `note` | string | 口径说明 | `"computed on log returns, not prices"` |

### 4.3 波动率（`/volatility`）

| 字段 | 类型 | 单位 | 说明 | 示例 |
|---|---|---|---|---|
| `symbol` | string(32) | — | 品种 | `"EURUSD"` |
| `timeframe` | string(8) | — | 周期 | `"1D"` |
| `atr` | float \| null | 报价单位 | ATR(14) | `0.0045` |
| `atr_pct` | float \| null | % | ATR 占价格百分比 | `0.41` |
| `hv_annualized` | float \| null | 年化（小数/ % 口径见 §1） | 年化历史波动率 | `0.072` |
| `hv_percentile` | float \| null | 0..100 | 历史分位 | `63.0` |
| `rank` | int \| null | 排名 | — | `5` |
| `change` | float \| null | 同 `atr` 单位 | 较上期变化 | `0.002` |
| `window` | int | 窗口长度 | `20` |
| `sample_size` | int | 有效样本 | `120` |
| `as_of` | datetime | UTC | 截止时刻 | `"2026-12-01T00:00:00Z"` |
| `status` | string(16) | 状态枚举 | 输入状态 | `"REFERENCE"` |
| `provider` | string(32) | — | 输入提供方 | `"frankfurter"` |

### 4.4 技术指标（`/indicators`）

顶层: `symbol`、`timeframe`、`series`、`provenance`。`series` 键与取值:

| 键 | 结构 | 序列元素 | 示例值 |
|---|---|---|---|
| `ema20` | 序列 | `{t, v}` | `{"t":"2026-12-01","v":1.0901}` |
| `ema50` | 序列 | `{t, v}` | — |
| `ema100` | 序列 | `{t, v}` | — |
| `ema200` | 序列 | `{t, v}` | — |
| `sma20` | 序列 | `{t, v}` | — |
| `sma50` | 序列 | `{t, v}` | `{"t":"2026-12-01","v":1.0880}` |
| `sma200` | 序列 | `{t, v}` | — |
| `rsi14` | 序列 | `{t, v}`，v ∈ [0,100] | `{"t":"2026-12-01","v":55.2}` |
| `atr14` | 序列 | `{t, v}` | `{"t":"2026-12-01","v":0.0045}` |
| `macd` | 对象 | `macd[]`、`signal[]`、`hist[]`，元素 `{t, v}` | `{"macd":[{"t":"...","v":0.01}], "signal":[...], "hist":[...]}` |
| `bb20` | 对象 | `middle[]`、`upper[]`、`lower[]`，元素 `{t, v}` | — |

未知指标键 ⇒ 400 `VALIDATION_ERROR`；样本不足 ⇒ 序列省略并写入 `meta.warnings`。

## 5. 宏观与持仓对象字段

### 5.1 宏观序列（`/macro/series`）

| 字段 | 类型 | 枚举/单位 | 说明 | 示例 |
|---|---|---|---|---|
| `series_id` | string(32) | FRED 系列 ID | 主键 | `"CPIAUCSL"` |
| `name` | string(128) | — | 系列名 | `"US CPI (all items)"` |
| `country` | string(8) \| null | 国家代码 | — | `"US"` |
| `frequency` | string(8) \| null | `D,W,M,Q,A` | 发布频率 | `"M"` |
| `unit` | string(32) \| null | 指数/十亿美元/千人/% | 计量单位 | `"index"` |
| `source` | string(16) | `FRED` 等 | 上游 | `"FRED"` |
| `status` | string(16) | 状态枚举 | 序列可得性 | `"UNAVAILABLE"` |
| `requires_api_key` | bool | — | 是否需要 Key | `true` |
| `last_observation_date` | string(16) \| null | `YYYY-MM-DD` | 最新观察日 | `null` |
| `last_release_date` | string(16) \| null | `YYYY-MM-DD` | 最新发布日 | `null` |
| `note` | string(256) \| null | — | 说明 | `"FRED_API_KEY not configured"` |

### 5.2 宏观观测（`/macro/observations`）

| 字段 | 类型 | 单位 | 说明 | 示例 |
|---|---|---|---|---|
| `series_id` | string(32) | — | 所属系列 | `"CPIAUCSL"` |
| `date` | string(16) | `YYYY-MM-DD` | **观察日**（指标所属期） | `"2026-10-01"` |
| `value` | float | 按 `unit` | 观测值 | `315.2` |
| `release_date` | string(16) \| null | `YYYY-MM-DD` | **发布日**；与观察日分字段，永不混用 | `null` |
| `is_revised` | bool | — | 是否为修订后值 | `false` |

### 5.3 COT 持仓（`/cot`）

顶层:

| 字段 | 类型 | 说明 | 示例 |
|---|---|---|---|
| `report_date` | string(16) | 持仓截止日（周二） | `"2026-11-25"` |
| `release_date` | string(16) \| null | 公开发布日（周五） | `"2026-11-29"` |
| `source` | string(16) | `CFTC` | `"CFTC"` |
| `status` | string(16) | 状态枚举 | `"UNAVAILABLE"` |
| `items` | array | 分币种持仓 | — |

`items[]` 元素（单位: 手数）:

| 字段 | 类型 | 说明 | 示例 |
|---|---|---|---|
| `currency` | string(8) | 币种 | `"EUR"` |
| `commercial_long` | int | 商业多头 | `0` |
| `commercial_short` | int | 商业空头 | `0` |
| `commercial_net` | int | 商业净持仓 | `0` |
| `noncommercial_long` | int | 非商业多头 | `0` |
| `noncommercial_short` | int | 非商业空头 | `0` |
| `noncommercial_net` | int | 非商业净持仓 | `0` |
| `nonreportable_long` | int | 非报告多头 | `0` |
| `nonreportable_short` | int | 非报告空头 | `0` |
| `net_change_wow` | int \| null | 周度净持仓差分 | `0` |
| `net_percentile` | float \| null | 历史分位 0..100 | `null` |

## 6. DB 表字段字典（对齐 models.py，17 表）

> 类型标注: `str(n)` = String(n)；`datetime` = `DateTime(timezone=True)`；`json` = SQLAlchemy `JSON`；`bool` = Boolean；`int` = Integer；`float` = Float。

### 6.1 `instruments`（品种登记）

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `symbol` | str(32) | PK | 规范品种代码 |
| `kind` | str(16) | 默认 `forex` | 品种类别 |
| `base` | str(8) \| null | — | 基准货币 |
| `quote` | str(8) \| null | — | 计价货币 |
| `display_name` | str(64) | — | 展示名 |
| `enabled` | bool | 默认 `true` | 启用标记 |
| `canonical` | bool | 默认 `true` | 规范方向标记 |
| `sort_order` | int | 默认 `0` | 展示排序 |
| `created_at` | datetime | — | 登记时刻（UTC） |

### 6.2 `data_providers`（Provider 注册）

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `name` | str(32) | PK | Provider 标识 |
| `display_name` | str(128) | — | 展示名 |
| `status` | str(16) | 默认 `UNAVAILABLE` | 状态枚举 |
| `requires_api_key` | bool | 默认 `false` | 是否需要 Key |
| `enabled` | bool | 默认 `true` | 启用标记 |
| `capabilities` | json | 默认 `{}` | 能力矩阵（§2.3） |
| `limitations` | json | 默认 `[]` | 限制说明列表 |
| `license_note` | str(256) \| null | — | 授权备注；未知 `UNKNOWN` |
| `last_check` | datetime \| null | — | 最近健康巡检时刻 |
| `last_error` | str(512) \| null | — | 最近错误摘要 |

### 6.3 `market_quotes`（最新报价快照）

唯一键: `(symbol, timeframe, provider)`。

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `id` | int | PK 自增 | — |
| `symbol` | str(32) | 索引 | 品种 |
| `timeframe` | str(8) | — | 周期 |
| `provider` | str(32) | — | 提供方 |
| `bid` | float \| null | — | 买价 |
| `ask` | float \| null | — | 卖价 |
| `mid` | float \| null | — | 中间价 |
| `price` | float \| null | — | 报价（= mid） |
| `change` | float \| null | — | 绝对变化 |
| `change_pct` | float \| null | % | 百分比变化 |
| `price_type` | str(16) | 默认 `mid` | 价格类型 |
| `status` | str(16) | — | 状态枚举 |
| `is_simulated` | bool | 默认 `false` | 演示标记 |
| `is_aggregated` | bool | 默认 `false` | 聚合标记 |
| `source_timestamp` | str(32) \| null | — | 上游时刻 |
| `received_timestamp` | datetime | — | 收到时刻（UTC） |
| `note` | str(512) \| null | — | 口径说明 |

### 6.4 `market_candles`（K 线）

唯一键: `(symbol, timeframe, provider, ts)`。

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `id` | int | PK 自增 | — |
| `symbol` | str(32) | 索引 | 品种 |
| `timeframe` | str(8) | 索引 | 周期 |
| `provider` | str(32) | — | 提供方 |
| `ts` | datetime | 索引 | 桶起点（UTC） |
| `open` | float | — | 开盘价 |
| `high` | float | — | 最高价 |
| `low` | float | — | 最低价 |
| `close` | float | — | 收盘价 |
| `volume` | float \| null | — | 成交量；无则 `null` |
| `status` | str(16) | — | 状态枚举 |
| `is_simulated` | bool | 默认 `false` | 演示标记 |
| `is_aggregated` | bool | 默认 `false` | 聚合标记 |
| `aggregated_from` | str(8) \| null | — | 聚合来源周期 |
| `source_timestamp` | str(32) \| null | — | 上游时刻 |
| `received_timestamp` | datetime | — | 收到时刻（UTC） |

### 6.5 `currency_strength`（货币强度快照）

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `id` | int | PK 自增 | — |
| `timeframe` | str(8) | 索引 | 周期 |
| `as_of` | datetime | 索引 | 截止时刻（UTC） |
| `currency` | str(8) | — | 货币 |
| `strength` | float | — | 强度值 |
| `rank` | int | — | 排名 |
| `change` | float | 默认 `0.0` | 强度变化 |
| `confidence` | float | 默认 `0.0` | 置信度 [0,1] |
| `sample_size` | int | 默认 `0` | 样本量 |
| `quality` | str(16) | 默认 `OK` | 质量标记 |
| `constraint_sum` | float | 默认 `0.0` | 约束残差 |
| `pairs_used` | int | 默认 `0` | 参与对数 |
| `provider` | str(32) | — | 输入提供方 |
| `status` | str(16) | — | 输入状态 |
| `updated_at` | datetime | — | 计算时刻（UTC） |

### 6.6 `correlation_results`（相关性快照）

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `id` | int | PK 自增 | — |
| `symbols` | json | string[] | 品种清单 |
| `window` | int | — | 窗长 |
| `method` | str(16) | `pearson`/`spearman` | 方法 |
| `timeframe` | str(8) | — | 周期 |
| `matrix` | json | float[][] | 相关矩阵 |
| `sample_size` | int | 默认 `0` | 有效样本 |
| `as_of` | datetime | — | 截止时刻 |
| `provider` | str(32) | — | 输入提供方 |
| `status` | str(16) | — | 输入状态 |
| `created_at` | datetime | — | 计算时刻（UTC） |

### 6.7 `volatility_results`（波动率快照）

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `id` | int | PK 自增 | — |
| `symbol` | str(32) | 索引 | 品种 |
| `timeframe` | str(8) | — | 周期 |
| `window` | int | — | 窗口长度 |
| `atr` | float \| null | — | ATR |
| `atr_pct` | float \| null | % | ATR 百分比 |
| `hv_annualized` | float \| null | — | 年化波动率 |
| `hv_percentile` | float \| null | 0..100 | 历史分位 |
| `rank` | int \| null | — | 排名 |
| `change` | float \| null | — | 变化 |
| `sample_size` | int | 默认 `0` | 样本量 |
| `as_of` | datetime | — | 截止时刻 |
| `provider` | str(32) | — | 输入提供方 |
| `status` | str(16) | — | 输入状态 |
| `created_at` | datetime | — | 计算时刻（UTC） |

### 6.8 `technical_indicators`（指标结果）

唯一键: `(symbol, timeframe, indicator)`。

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `id` | int | PK 自增 | — |
| `symbol` | str(32) | 索引 | 品种 |
| `timeframe` | str(8) | — | 周期 |
| `indicator` | str(16) | — | 指标键（§4.4） |
| `series` | json | — | 指标序列/对象 |
| `computed_at` | datetime | — | 计算时刻（UTC） |
| `provider` | str(32) | — | 输入提供方 |
| `status` | str(16) | — | 输入状态 |

### 6.9 `macro_series` / `macro_observations`

`macro_series` 主键 `series_id`；列: `name`(str128)、`country`(str8|null)、`frequency`(str8|null)、`unit`(str32|null)、`source`(str16, 默认 `FRED`)、`status`(str16, 默认 `UNAVAILABLE`)、`requires_api_key`(bool, 默认 `true`)、`last_observation_date`(str16|null)、`last_release_date`(str16|null)、`note`(str256|null)；一对多 `observations`。

`macro_observations` 唯一键 `(series_id, date)`；列: `id`(int PK)、`series_id`(FK → macro_series, CASCADE)、`date`(str16 观察日)、`value`(float)、`release_date`(str16|null 发布日)、`is_revised`(bool, 默认 `false`)。

### 6.10 `cot_positions`（COT 周度快照）

唯一键: `(report_date, currency)`。

| 列 | 类型 | 约束/默认 | 说明 |
|---|---|---|---|
| `id` | int | PK 自增 | — |
| `report_date` | str(16) | 索引 | 持仓截止日（周二） |
| `release_date` | str(16) \| null | — | 发布日（周五） |
| `currency` | str(8) | — | 币种 |
| `commercial_long` | int | 默认 `0` | 商业多头 |
| `commercial_short` | int | 默认 `0` | 商业空头 |
| `commercial_net` | int | 默认 `0` | 商业净持仓 |
| `noncommercial_long` | int | 默认 `0` | 非商业多头 |
| `noncommercial_short` | int | 默认 `0` | 非商业空头 |
| `noncommercial_net` | int | 默认 `0` | 非商业净持仓 |
| `nonreportable_long` | int | 默认 `0` | 非报告多头 |
| `nonreportable_short` | int | 默认 `0` | 非报告空头 |
| `net_change_wow` | int \| null | — | 周度差分 |
| `net_percentile` | float \| null | 0..100 | 历史分位 |
| `source` | str(16) | 默认 `CFTC` | 上游 |
| `status` | str(16) | 默认 `UNAVAILABLE` | 状态枚举 |

### 6.11 用户与工作区表（非行情数据，字段简列）

- `watchlists`: `id`(int PK)、`name`(str64)、`is_default`(bool)、`created_at`、`updated_at`(datetime)；一对多 `items`。
- `watchlist_items`: 唯一键 `(watchlist_id, symbol)`；`id`(int PK)、`watchlist_id`(FK CASCADE)、`symbol`(str32)、`sort_order`(int)、`added_at`(datetime)。
- `workspaces`: `id`(str32 PK)、`name`(str64)、`layout_mode`(str16, `terminal|modern`)、`layout_json`(json)、`is_default`(bool)、`created_at`、`updated_at`(datetime)。
- `workspace_layouts`: 唯一键 `(workspace_id, layout_name)`；`id`(int PK)、`workspace_id`(FK CASCADE)、`layout_name`(str64)、`layout_json`(json)。
- `system_settings`: `key`(str64 PK)、`value_json`(json)、`updated_at`(datetime)。
- `data_quality_logs`: `id`(int PK)、`level`(str16, 默认 `WARNING`)、`provider`(str32|null)、`symbol`(str32|null)、`timeframe`(str8|null)、`message`(str512)、`detail`(json|null)、`created_at`(datetime, 索引)。

## 7. 信封与错误对象字段

### 7.1 成功信封（API_SPEC §1）

| 字段 | 类型 | 说明 |
|---|---|---|
| `data` | any | 业务载荷 |
| `meta.status` | str(16) | 载荷主状态；列表/矩阵为众数状态，单项状态在各自对象内 |
| `meta.provider` | str(32) | 提供方；组合载荷 `"mixed"` |
| `meta.generated_at` | datetime | 生成时刻（UTC） |
| `meta.warnings` | string[] | 降级说明列表 |
| `meta.status_counts` | json \| 可选 | 状态分布汇总 |

### 7.2 错误信封

| 字段 | 类型 | 说明 |
|---|---|---|
| `error.code` | str | `INVALID_SYMBOL, UNSUPPORTED_TIMEFRAME, PROVIDER_UNAVAILABLE, INSUFFICIENT_DATA, NOT_FOUND, VALIDATION_ERROR, CONFLICT, INTERNAL_ERROR` |
| `error.message` | str | 人类可读信息 |
| `error.detail` | json \| null | 上下文（如 symbol、timeframe、supported 列表） |

HTTP 映射: 400（前五个业务错误码）、404 `NOT_FOUND`、409 `CONFLICT`、422 `VALIDATION_ERROR`、500 `INTERNAL_ERROR`。

## 8. 字段使用禁令（边界校验依据）

1. `status=UNAVAILABLE` 的对象不携带价格；`price/bid/ask/mid` 为 `null`。
2. `is_simulated=true` 不得出现在 `DATA_MODE=live` 响应中。
3. 未提供 `bid/ask` 时必须为 `null`，不得用 `mid` 填充。
4. `volume` 无真实来源必须为 `null`；图表隐藏成交量窗。
5. `source_timestamp` 与 `received_timestamp` 不得互相覆盖；观察日与发布日不得混用。
6. `license` 未知写 `UNKNOWN`；任何字段不得声明未经核实的商用授权。
