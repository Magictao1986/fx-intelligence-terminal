# FX Intelligence Terminal V1.0 — API 规格说明（已冻结 FROZEN）

> 负责人：A0。状态：**已冻结（FROZEN）**。任何变更都需要一份 ADR，并且必须先更新本文件。
> 基础路径：`/api/v1`。所有时间戳均为 ISO-8601 UTC 字符串。
> 前端与后端必须与本文档中的字段名逐字一致。

## 1. 统一响应包（envelope）

每个 2xx REST 响应使用：

```json
{
  "data": <payload>,
  "meta": {
    "status": "REFERENCE",
    "provider": "frankfurter",
    "generated_at": "2026-12-02T03:00:00Z",
    "warnings": []
  }
}
```

* `meta.status` ∈ `LIVE | DELAYED | EOD | REFERENCE | HISTORICAL | SIMULATED | UNAVAILABLE`。对于单一主实体的响应包（报价、K 线、指标），即为该实体的状态；对于列表 / 矩阵类响应包，取各项中**出现频次最高**的状态；每项仍携带自己的 `status` 字段，`meta.status_counts`（可选映射表）可汇总分布。
* **控制面响应**（health、providers/status、关注列表、工作区——由本地服务而非行情数据源产生的数据）使用 `meta.status = "LIVE"`，`meta.provider = "system"` 或 `"local"`，含义为“由当前运行中的服务即时生成”。绝不能用 `UNAVAILABLE` 描述自身的交付状态，因为 `UNAVAILABLE` 保留给缺失的行情数据。
* `meta.provider` 为产生该响应包的 provider（组合型响应包为 `"mixed"`）。
* `meta.warnings` 是人类可读字符串列表，说明降级原因（例如缺少 API Key）。

### 错误响应包（非 2xx）

```json
{
  "error": {
    "code": "UNSUPPORTED_TIMEFRAME",
    "message": "timeframe '1h' is not available for EURUSD",
    "detail": {"symbol": "EURUSD", "timeframe": "1h", "supported": ["1D", "1W"]}
  }
}
```

错误码：`INVALID_SYMBOL`, `UNSUPPORTED_TIMEFRAME`, `PROVIDER_UNAVAILABLE`, `INSUFFICIENT_DATA`,
`NOT_FOUND`, `VALIDATION_ERROR`, `CONFLICT`, `INTERNAL_ERROR`。
HTTP 状态：前五个为 400，`NOT_FOUND` 为 404，`CONFLICT` 为 409，pydantic `VALIDATION_ERROR` 为 422，`INTERNAL_ERROR` 为 500。

## 2. 领域对象

### 2.1 溯源信息（provenance）（每个报价 / K 线序列 / 分析行都携带）

```json
{
  "symbol": "EURUSD",
  "provider": "frankfurter",
  "timeframe": "1D",
  "price_type": "mid",
  "status": "REFERENCE",
  "is_simulated": false,
  "is_aggregated": false,
  "aggregated_from": null,
  "source_timestamp": "2026-12-01",
  "received_timestamp": "2026-12-02T03:00:00Z",
  "ohlc_construction": "flat",
  "license": "ECB reference rates — attribution required",
  "note": "ECB daily reference rate, not a real-time quote"
}
```

### 2.2 周期（timeframe）与品种

* 周期：`1m, 5m, 15m, 30m, 1h, 4h, 1D, 1W`（仅支持 `1D` 的 provider **只能**通过聚合完整的真实 `1D` K 线暴露 `1W`，并标注 `is_aggregated=true`）。
* 外汇品种（28 个，规范方向，无反向重复）：
  `EURUSD EURGBP EURJPY EURCHF EURCAD EURAUD EURNZD GBPUSD GBPJPY GBPCHF GBPCAD GBPAUD GBPNZD
  AUDUSD AUDJPY AUDCHF AUDCAD AUDNZD NZDUSD NZDJPY NZDCHF NZDCAD USDJPY USDCHF USDCAD CADJPY
  CADCHF CHFJPY`
* 跨资产：`DXY`、`XAUUSD`（必需，无 Key 时可为 `UNAVAILABLE`）；保留品种：`US10Y US02Y SPX NASDAQ WTI BTCUSD`。

## 3. 端点

### GET /api/v1/health
```json
{"data": {"status": "ok", "version": "1.0.0", "mode": "demo", "time_utc": "...",
          "database": "ok", "providers": [{"name": "frankfurter", "healthy": true}]},
 "meta": {...}}
```

### GET /api/v1/providers/status
```json
{"data": [{
   "name": "frankfurter",
   "display_name": "Frankfurter — ECB daily reference rates",
   "enabled": true,
   "healthy": true,
   "last_check": "2026-12-02T03:00:00Z",
   "data_status": "REFERENCE",
   "requires_api_key": false,
   "capabilities": {
     "timeframes": ["1D", "1W"],
     "native_timeframes": ["1D"],
     "aggregated_timeframes": ["1W"],
     "symbols": ["EURUSD", "EURGBP"],
     "realtime": false,
     "volume": false
   },
   "limitations": ["ECB working-day reference rates", "no volume"],
   "license_note": "ECB reference rates; attribution required",
   "last_error": null
 }], "meta": {...}}
```

### GET /api/v1/market/instruments
```json
{"data": [{"symbol": "EURUSD", "kind": "forex", "base": "EUR", "quote": "USD",
           "display_name": "EUR/USD", "enabled": true, "canonical": true}],
 "meta": {"status": "REFERENCE", "provider": "mixed", "generated_at": "...", "warnings": [],
          "capabilities": {
            "EURUSD": {"timeframes": ["1D", "1W"], "native": ["1D"], "aggregated": ["1W"],
                       "provider": "frankfurter", "status": "REFERENCE"},
            "DXY": {"timeframes": [], "native": [], "aggregated": [],
                    "provider": null, "status": "UNAVAILABLE"}}}}
```
`meta.capabilities` 是前端用于禁用不支持周期的**周期能力矩阵**。`status: "UNAVAILABLE"` 的品种 `timeframes` 列表为空。

### GET /api/v1/market/symbols
`{"data": ["EURUSD", "EURGBP", ...], "meta": {...}}`

### GET /api/v1/market/quote?symbol=EURUSD
```json
{"data": {"symbol": "EURUSD", "price": 1.0907, "bid": null, "ask": null, "mid": 1.0907,
          "change": 0.0012, "change_pct": 0.11,
          "provider": "frankfurter", "timeframe": "1D", "price_type": "mid",
          "status": "REFERENCE", "is_simulated": false, "is_aggregated": false,
          "source_timestamp": "2026-12-01", "received_timestamp": "...",
          "note": "ECB daily reference rate, not a real-time quote"},
 "meta": {...}}
```
`bid`/`ask` 仅在 provider 确实提供时非 `null`。`price == mid` 恒成立。

### GET /api/v1/market/quotes?symbols=EURUSD,GBPUSD
`{"data": [<quote>, ...], "meta": {...}}` — 不可用品种从 `data` 中省略，并列入
`meta.warnings`。`symbols` 为空 ⇒ 默认主流品种。

### GET /api/v1/market/candles?symbol=EURUSD&timeframe=1D&limit=300
```json
{"data": {
   "symbol": "EURUSD", "timeframe": "1D", "count": 300,
   "candles": [{"t": "2026-11-28", "o": 1.0893, "h": 1.0893, "l": 1.0893, "c": 1.0907, "v": null}],
   "provenance": {<Provenance>}
 }, "meta": {...}}
```
* `limit` 默认 300，最大 2000。
* provider 无真实成交量时 `v` 为 `null`（绝不合成成交量）。
* 不支持的周期 ⇒ HTTP 400 `UNSUPPORTED_TIMEFRAME`（绝不插值数据）。

### GET /api/v1/currency-strength?timeframe=1D
```json
{"data": {"timeframe": "1D", "as_of": "2026-12-01", "method": "wls-log-return",
          "constraint": "sum(S)=0",
          "currencies": [{"currency": "USD", "strength": 0.0012, "rank": 1, "change": 0.0003,
                          "change_comparable": true, "change_reason": null,
                          "confidence": 0.82, "sample_size": 28, "quality": "OK"}],
          "constraint_sum": 0.0, "pairs_used": 28, "updated_at": "...",
          "source": {"provider": "frankfurter", "status": "REFERENCE"}},
 "meta": {...}}
```
恰好 8 个币种；`abs(constraint_sum) < 1e-9`。

### GET /api/v1/correlation?symbols=EURUSD,GBPUSD&window=100&method=pearson
```json
{"data": {"symbols": ["EURUSD", "GBPUSD"], "window": 100, "method": "pearson",
          "timeframe": "1D", "matrix": [[1.0, 0.62], [0.62, 1.0]],
          "sample_size": 98, "as_of": "...",
          "note": "computed on log returns, not prices"}, "meta": {...}}
```
`method` ∈ `pearson | spearman`。`window` ∈ 整数 10..500。`symbols` 2..12 个，默认 8 个主流品种。

### GET /api/v1/volatility?timeframe=1D&window=20
`{"data": [{"symbol": "EURUSD", "timeframe": "1D", "atr": 0.0045, "atr_pct": 0.41,
            "hv_annualized": 0.072, "hv_percentile": 63.0, "rank": 5, "change": 0.002,
            "window": 20, "sample_size": 120, "as_of": "...", "status": "REFERENCE",
            "provider": "frankfurter"}], "meta": {...}}`

### GET /api/v1/indicators?symbol=EURUSD&timeframe=1D&indicators=ema20,ema50,rsi,macd,atr,bb
```json
{"data": {"symbol": "EURUSD", "timeframe": "1D",
          "series": {
            "ema20": [{"t": "...", "v": 1.0901}],
            "sma50": [{"t": "...", "v": 1.0880}],
            "rsi14": [{"t": "...", "v": 55.2}],
            "atr14": [{"t": "...", "v": 0.0045}],
            "macd": {"macd": [{"t": "...", "v": 0.001}], "signal": [...], "hist": [...]},
            "bb20": {"middle": [...], "upper": [...], "lower": [...]}
          },
          "provenance": {<Provenance>}}, "meta": {...}}
```
请求的指标键：`ema20 ema50 ema100 ema200 sma20 sma50 sma200 rsi macd atr bb`。
未知键 ⇒ 400 `VALIDATION_ERROR`。K 线不足 ⇒ 省略对应序列并写入 `meta.warnings`。

### GET /api/v1/macro/series
```json
{"data": [{"series_id": "CPIAUCSL", "name": "US CPI (all items)", "country": "US",
           "frequency": "M", "unit": "index", "source": "FRED", "status": "UNAVAILABLE",
           "requires_api_key": true, "last_observation_date": null,
           "last_release_date": null, "note": "FRED_API_KEY not configured"}], "meta": {...}}
```

### GET /api/v1/macro/observations?series_id=CPIAUCSL
`{"data": {"series_id": "CPIAUCSL", "observations": [{"date": "2026-10-01", "value": 315.2,
"release_date": null, "is_revised": false}]}, "meta": {...}}`
`date` = 观测日期；`release_date` = 发布日期（独立字段，绝不混淆）。
无 Key 的序列 ⇒ HTTP 200，`data.observations == []` 且 `meta.status = "UNAVAILABLE"` 并附警告；
或 HTTP 400 `PROVIDER_UNAVAILABLE`——列表视图后端采用 **200 + UNAVAILABLE**。

### GET /api/v1/cot
`{"data": {"report_date": "2026-11-25", "release_date": "2026-11-29", "source": "CFTC",
"status": "UNAVAILABLE", "items": [{"currency": "EUR", "commercial_long": 0,
"commercial_short": 0, "commercial_net": 0, "noncommercial_long": 0, "noncommercial_short": 0,
"noncommercial_net": 0, "nonreportable_long": 0, "nonreportable_short": 0,
"net_change_wow": 0, "net_percentile": null}]}, "meta": {...}}`

### 关注列表（Watchlist）
* `GET /api/v1/watchlist` → `{"data": {"id": 1, "name": "Default",
  "items": [{"symbol": "EURUSD", "sort_order": 0, "added_at": "..."}]}, "meta": {...}}`
* `POST /api/v1/watchlist` body `{"symbol": "EURUSD"}` → 201，响应包 = 完整关注列表。
  重复 ⇒ 409 `CONFLICT`。未知品种 ⇒ 400 `INVALID_SYMBOL`。
* `DELETE /api/v1/watchlist?symbol=EURUSD` → `{"data": {"deleted": true}, ...}`（不存在则 404）。
* `PUT /api/v1/watchlist/order` body `{"symbols": [...]}` → 重排后的关注列表（额外端点，已冻结）。

### 工作区（Workspaces）
* `GET /api/v1/workspaces` → `{"data": [{"id": "ws_ab12", "name": "My Terminal",
  "layout_mode": "terminal", "layout_json": {...}, "is_default": true,
  "created_at": "...", "updated_at": "..."}], "meta": {...}}`
* `POST /api/v1/workspaces` body `{"name": "...", "layout_mode": "terminal|modern",
  "layout_json": {...}, "is_default": false}` → 201 工作区。
* `PUT /api/v1/workspaces/{id}` body 上述字段的任意子集 → 更新后的工作区（id 未知则 404）。
* `DELETE /api/v1/workspaces/{id}` → `{"data": {"deleted": true}, ...}`。
`layout_mode` ∈ `terminal | modern`。`layout_json` 为不透明对象：
`{"widgets": [{"id": "w1", "type": "strength", "x": 0, "y": 0, "w": 4, "h": 6, "props": {}}]}`

## 4. WebSocket

### /ws/market
客户端 → 服务端：
```json
{"action": "subscribe", "symbols": ["EURUSD", "GBPUSD"]}
{"action": "unsubscribe", "symbols": ["EURUSD"]}
{"action": "ping"}
```
服务端 → 客户端（每 `WS_PUSH_INTERVAL` 秒，默认 5）：
```json
{"type": "quote", "data": {<Quote>}, "meta": {"status": "...", "provider": "...", "generated_at": "..."}}
{"type": "pong", "data": {"time_utc": "..."}}
```
订阅时服务端立即为每个品种推送一份快照。

### /ws/dashboard
服务端每 10 秒推送：
```json
{"type": "dashboard",
 "data": {"quotes": [<Quote>], "strength": {<currency-strength data>},
          "providers": [<provider status>], "generated_at": "..."},
 "meta": {...}}
```

## 5. API 边界强制执行的数据完整性规则

1. 除非 provider 可验证地流式推送实时价格，响应包绝不标注 `LIVE`。
2. Frankfurter 响应包恒为 `REFERENCE`（日频）或 `HISTORICAL`；Frankfurter 的 `1W` 为
   `is_aggregated=true, aggregated_from="1D"`，状态 `REFERENCE`。
3. 未配置 provider 的 `DXY` / `XAUUSD` ⇒ 状态 `UNAVAILABLE`；列表/报价视图返回 HTTP 200 并附说明性警告；不可用品种的单报价 ⇒ 200，
   `status:"UNAVAILABLE"`，`price: null`。
4. `SIMULATED` 响应包仅来自 `DemoProvider`，携带 `is_simulated=true`，绝不进入
   `DATA_MODE=live` 响应。
5. 除非确实提供，成交量为 `null`。


## 二次审计契约补充（2026-12-03）

- 货币强弱每行 `strength/rank/change/confidence` 可为 `null`；`available=false` 与 `reason=CURRENCY_NOT_IN_IDENTIFIABLE_COMPONENT` 表示不可识别，绝不使用 0 占位。
- 强弱、相关性、波动率响应 envelope 的 `meta.coverage` 含 `requested/available/missing/missing_reasons/stale_symbols/sample_start/sample_end`；强弱另含可识别/不可识别货币与 `complete_ranking`。
- 波动率 `hv_percentile` 为 `number | null`，UI 对 null 显示 `—`；`rank` 是 HV Rank（1=最低），不是 ATR% 排名。
- 相关性 payload 必须包含 `timeframe`。
- Frankfurter 所有蜡烛时间戳为 ISO-8601 UTC；1W 仅包含已结束 ISO 周，标签固定为该周周一 `T00:00:00Z`。

## 修复包复核契约补充（2026-12-03）

- 强弱每行新增 `change_comparable` 与 `change_reason`（`COVERAGE_SET_CHANGED` / `NO_PREVIOUS_SAMPLE` / `null`）。可识别货币集合与上一期不同时 `change=null`，因为零和约束的重新中心化会让所有货币同向平移，那属于覆盖集合造成的假变化；`meta.coverage.change_comparable=false` 且 `meta.warnings` 含 `COVERAGE_CHANGED`。
- `GET /api/v1/providers/status` 中 Twelve Data 行新增 `budget`：`{"day":"2026-12-03","limit":800,"used":N,"remaining":M}`。额度为本地 UTC 日持久化计数，用尽后不再发出上游请求，`last_error` 说明原因，行情按 stale/缺失降级。
- 上游限流为严格滑动窗口：任意 60 秒内不超过 `TWELVEDATA_RPM`（默认 8）次；`Retry-After` 冷却独立保存，不被后续请求缩短。
- 前端波动率页默认只请求当前周期，热力图其他周期由用户手动添加（每周期约 28 次上游品种请求）；强弱页跨周期对比同理，标题中的周期数量必须等于实际加载并返回数据的周期数。
