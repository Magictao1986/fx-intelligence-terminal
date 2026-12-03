# FX Intelligence Terminal V1.0 — 数据源审计（DATA SOURCE AUDIT）

> Owner: A2（数据架构师）. Status: Working draft for V1.0.
> 基准契约: `docs/API_SPEC.md`（FROZEN）。本文所有字段命名、状态枚举与 Provenance 结构必须与该文件一致。
> 审计日期: 2026-12-02（Asia/Shanghai）。审计环境: 云主机 Linux；当前环境**未配置** `TWELVE_DATA_API_KEY`、`FRED_API_KEY` 及任何商业行情 Key。
> 诚信口径: 无法在本次会话中核实的项目一律写 `UNKNOWN`，并注明尝试过的手段；**禁止把"免费获取"写成"可商用"**；**禁止把参考汇率标注为实时**。

## 0. 审计方法与口径

1. 对每个可达端点执行真实 `curl` 探测（超时 12s），记录 HTTP 状态码、响应片段与可解析字段。
2. 网页类条款（定价、授权、配额）以本次会话抓取到的静态 HTML 为准；页面由前端脚本渲染、静态 HTML 中缺失的数字，标 `UNKNOWN`，不引用历史印象值。
3. 授权结论按四层分开，互不替代：
   - **免费获取**: 注册/不注册即可拿到数据响应；
   - **个人使用**: 可用于个人学习、本地实验、非公开原型；
   - **公开展示**: 可作为面向公众的产品/网站/大屏数据源；
   - **商业再分发**: 可嵌入商用产品、转售、SaaS 内嵌或批量再分发。
4. 状态词汇表（封闭枚举，见 API_SPEC §1）:
   `LIVE | DELAYED | EOD | REFERENCE | HISTORICAL | SIMULATED | UNAVAILABLE`。
5. 本次实测的真实响应片段见 §1；逐项审计表见 §2；逐源授权详评见 §3；成本对比见 §4；品种级方案见 §5；模式结论见 §6。

## 1. 本次实测的真实响应片段（不可改写的证据）

### 1.1 Frankfurter — latest（HTTP 200，已复核）

请求:

```
GET https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD,JPY
```

响应体（原样摘录）:

```json
{"amount":1.0,"base":"EUR","date":"2026-12-01","rates":{"JPY":174.37,"USD":1.0907}}
```

结构要点: 无 `bid`/`ask`；单一中间价参考；`date` 为 ECB 参考日，不是成交时刻；无成交量字段。

### 1.2 Frankfurter — 历史序列（HTTP 200，已复核）

请求:

```
GET https://api.frankfurter.dev/v1/2024-01-01..2024-01-08?base=EUR&symbols=USD,JPY
```

响应体（原样摘录，节选）:

```json
{
  "amount": 1.0,
  "base": "EUR",
  "start_date": "2023-12-29",
  "end_date": "2024-01-08",
  "rates": {
    "2023-12-29": {"JPY": 156.33, "USD": 1.105},
    "2024-01-02": {"JPY": 155.68, "USD": 1.0956},
    "2024-01-03": {"JPY": 156.16, "USD": 1.0919},
    "2024-01-04": {"JPY": 157.91, "USD": 1.0953},
    "2024-01-05": {"JPY": 158.57, "USD": 1.0921},
    "2024-01-08": {"JPY": 158.19, "USD": 1.0946}
  }
}
```

结构要点: 返回区间可向前多取一个 ECB 工作日（`start_date` 早于请求起点）；键为日历日；仅工作日；无分钟线、无成交量、无 DXY、无 XAUUSD。

### 1.3 Frankfurter — 非 fiat 品种探测（HTTP 404）

请求:

```
GET https://api.frankfurter.dev/v1/latest?base=USD&symbols=XAU,DXY
```

响应体（原样摘录）:

```json
{"message":"not found"}
```

结论: 端点不提供贵金属与美元指数；`/v1/currencies` 仅列出法币清单。

### 1.4 Twelve Data — 无 Key 探测（HTTP 401）

请求:

```
GET https://api.twelvedata.com/quote?symbol=EUR/USD
```

响应体（原样摘录）:

```json
{"code":401,"message":"**apikey** parameter is incorrect or not specified. You can get your free API key instantly following this link: https://twelvedata.com/pricing. If you believe that everything is correct, you can contact us at https://twelvedata.com/contact/customer","status":"error"}
```

### 1.5 FRED — 无 Key 探测（HTTP 400）

请求:

```
GET https://api.stlouisfed.org/fred/series?series_id=CPIAUCSL&file_type=json
```

响应体（原样摘录）:

```json
{"error_code":400,"error_message":"Bad Request.  Variable api_key is not set.  Read https://fred.stlouisfed.org/docs/api/api_key.html for more information."}
```

### 1.6 CFTC — 周度 COT 批量文本（HTTP 200，已复核）

请求:

```
GET https://www.cftc.gov/dea/newcot/FinFutWk.txt
```

响应: HTTP 200，73,783 字节；首条记录（原样摘录，节选字段）:

```
"CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE",261124,2026-11-24,090741,CME ,00,090 ,  395468,  149969,   81864,   42893,  114837,  105846,    6638,   36362,  108159,    2091,   13641,    6072,    2025,  368456,  355588,   27012,   39880,  37282,    1093,    1691,   41103,   -6234,   -9860, ... "(CONTRACTS OF CAD 100,000)","090741","CME ","090 ","F10","FutOnly"
```

字段含义（按 CFTC 标准 COT 格式）: 品种-交易所、报告周内日期（YYMMDD `261124`）、观察日（`2026-11-24`，周二持仓）、发布时刻（`090741`，美东）、交易所代码、商业/非商业/非报告多头空头与净持仓、周度变化、持仓占比等。**报告日（持仓截止周二）与发布日（周五）必须分字段存储，不得混用。**

### 1.7 其他可达性记录

| 探测目标 | HTTP | 记录 |
|---|---|---|
| `https://twelvedata.com/pricing` | 200 | 1.15 MB 静态 HTML，内嵌套餐价格与配额文本（见 §3.3） |
| `https://fred.stlouisfed.org/docs/api/fred/series.html` | 200 | 文档页可达；配额条款静态 HTML 未给出 |
| `https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm` | 200 | COT 报告索引页可达 |
| `https://www.cftc.gov/dea/options/financial_lof.htm` | 200 | 金融期货+期权合并报告页可达（213,955 字节） |
| `https://www.cftc.gov/dea/futures/financial_large.htm` | 404 | 旧版期货单品种页路径已失效 |
| `https://www.cftc.gov/dea/futures/dea_fut.htm` | 404 | 旧版全市场页路径已失效 |
| `https://api.exchangerate.host/latest?base=EUR` | 301 | 跳转至 SwaggerHub/门户落地页；无 Key 免费 JSON 未确认 |
| `https://www.alphavantage.co/documentation/` | 200 | 文档可达；免费档日配额未出现在静态 HTML |
| `https://tradermade.com/pricing` | 200 | 定价页可达；免费档持续配额未在静态页给出 |
| `https://data.ecb.europa.eu/` | 200 | SDW 门户可达；数据集 API 精确 schema 未在本次会话解析 |

## 2. 数据源审计总表

> 字段顺序固定: Provider | Instrument Coverage | Real-time | Delay | Historical Depth | Timeframes | API Limit | WebSocket | Free Quota | Personal Use | Public Display | Commercial Use | Cost | Reliability | Decision.
> `UNKNOWN` = 本次会话未能核实；`N/A` = 该源形态上不存在该能力。

| Provider | Instrument Coverage | Real-time | Delay | Historical Depth | Timeframes | API Limit | WebSocket | Free Quota | Personal Use | Public Display | Commercial Use | Cost | Reliability | Decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Frankfurter | 28 对外汇（ECB 法币参考汇率推导交叉盘）；无 DXY、无 XAUUSD | No | ECB 工作日定盘（约 16:00 CET），非成交时刻；最新参考日滞后 1 个工作日量级 | 长（镜像 ECB EXR 存档；EUR 对自 1999 起，端点实际深度 UNKNOWN） | 原生 `1D`；`1W` 由完整 `1D` 聚合（`is_aggregated=true`） | UNKNOWN（公共实例未公布书面配额；本次两次探测均 200） | N/A | 免 Key 公开实例可用 | Yes（标注 ECB 来源） | 有条件 Yes：须署名 ECB 参考汇率，且不得呈现为实时行情 | UNKNOWN：ECB 参考汇率再分发条款需法务复核，禁止标注"可商用" | 0（API 访问） | 两次探测 200；开源维护，无 SLA | **V1.0 live-public 默认 FX 参考源（REFERENCE）** |
| ECB Data Portal / SDW | 欧元区宏观统计；EXR 欧元参考汇率（USD/JPY/GBP/CHF 等对 EUR）；收益率曲线等 | No | 日度定盘 / 月度 / 季度，按发布日程滞后 | 长存档（官方统计库） | D / M / Q；无盘中 | UNKNOWN（门户开放数据，书面速率限制未核实） | N/A | 门户与开放数据接口免费访问 | Yes（署名 ECB） | 有条件 Yes：署名要求；再分发边界 UNKNOWN | UNKNOWN：ECB 版权与再利用条款需复核 | 0（直接访问） | 官方统计源；稳定性高，SLA 按 ECB 公布 | 备选/兜底参考源；V1.0 不直连，保留接口位 |
| Twelve Data | 外汇、现货金属、指数、股票、加密（按套餐）；DXY/XAUUSD 在免费档是否可订阅 UNKNOWN；符号格式 `EUR/USD`、`XAU/USD` | 付费档提供实时/延迟；Basic 为延迟档，精确延迟 UNKNOWN | Basic 延迟（分钟级？UNKNOWN）；付费档按合同 | 按套餐；免费档历史深度 UNKNOWN（无 Key 不可验） | 文档列 1m/5m/15m/30m/45m/1h/4h/1D/1W/1M；免费档可用周期 UNKNOWN | Basic: 8 请求/分钟、800 请求/天（定价页静态文本）；付费档日额度 UNKNOWN | 文档提供 REST + WebSocket；**Basic 是否开放 WS UNKNOWN** | Basic $0：8/min，800/day | Yes（个人实验） | **No on Basic**：定价页明示 "Basic is not licensed for commercial use"；公开产品数据源须付费档 | Basic 明示 No；付费档按合同授权 | Basic $0；Grow $29/月（年付 $24/月，55/min）；付费阶梯 $49–$229/月；Ultra $329–$999/月 | 商业供应商；SLA 随付费档 | **V1.0 仅作升级选项**；无 Key 时能力矩阵置空，不接线 |
| FRED（St. Louis Fed） | 美国宏观：CPIAUCSL、PCEPI、PCE、PAYEMS、UNRATE、FEDFUNDS、DGS10、DGS2、GDPC1、GDP、DFEDTARU/L；不含非美政策利率 | No | 按发布日程滞后（周/月/季）；发布后仍可能修订；支持 vintage（realtime_start/end） | 长历史存档 | D（收益率/利率）/ W / M / Q | 注册免费 Key；书面日配额 UNKNOWN（静态文档未给出） | N/A | 注册即免费 Key；配额 UNKNOWN | Yes | 有条件 Yes：须署名 FRED / St. Louis Fed；批量再分发条款本次未核实 | UNKNOWN：商用再分发前必须复核 FRED 使用条款，禁止写"commercial OK" | 0（注册访问） | 官方联邦储备源；接口稳定 | **宏观主源， gated by `FRED_API_KEY`**；无 Key 时全部宏观序列 UNAVAILABLE |
| CFTC COT（公开批量文本/页面） | 金融期货持仓：CAD、CHF、GBP、JPY、EUR、AUD、NZD、MXN 等；商业/非商业/非报告多头空头 | No | 周度；持仓截止周二，周五发布（约 3 个交易日滞后） | 批量文本仅含近期周次；长历史归档路径本次未核实（UNKNOWN） | 周度（W） | UNKNOWN（公开批量文件，无书面速率上限） | N/A | 免费公开美国政府数据，无 Key | Yes | Yes：美国政府公开作品；建议署名 CFTC，不得暗示官方背书 | 公开作品性质；商用前仍需核对 CFTC 网站条款（UNKNOWN 细节） | 0 | 监管机构官方源；周度节奏稳定 | **COT 主源（live-public 可用）**；解析 `FinFutWk.txt`，报告日/发布日分字段 |
| TraderMade | 外汇、加密、金属；REST + WebSocket；实时行情在付费档 | 付费档实时；试用档 UNKNOWN | 按套餐刷新频率 | 按套餐；UNKNOWN | 按套餐；UNKNOWN | 按合同（刷新频率/月请求量/法律实体） | 提供 WS；试用需申请 7 天 WS trial | 仅见"1 个月免费"试用；持续免费配额 UNKNOWN | 试用/付费范围内 | 生产公开展示须付费授权 | 付费合同授权；试用不得用于生产 | 付费起 £149/月；企业档 £1,650/年起；企业定制报价 | 商业供应商 | **专业升级选项**；V1.0 不购买、不接线 |
| exchangerate.host | 历史上仅法币外汇；不支持 DXY/XAU | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 本次探测 301 跳转门户；免费档是否仍存在 UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 未验证 | **拒绝纳入 V1.0**；仅记录为已评估备选 |
| Alpha Vantage | 股票/外汇/加密；FOREX 端点含 XAU 作为币种；DXY 指数不直接提供 | 免费档 15 分钟延迟（静态文档 `entitlement=delayed`） | 免费档 15 分钟延迟 | UNKNOWN | 按端点；UNKNOWN | 免费档日请求数未出现在静态 HTML（UNKNOWN，不引用历史印象值） | 文档未在静态页确认 | 免费 Key 注册；配额 UNKNOWN | Yes（免费档实验） | 文档明示商用须 premium；公开产品展示不适用免费档 | 免费档 No；premium 按合同 | 免费档 $0；premium 价格静态页 UNKNOWN | 商业供应商 | **拒绝纳入 V1.0**；外汇已由 Frankfurter 覆盖，宏观由 FRED 覆盖 |

## 3. 逐源授权三层结论（免费获取 / 个人使用 / 公开展示 / 商业再分发）

### 3.1 Frankfurter

- **免费获取**: 是。公共实例免 Key，本次会话 `latest` 与历史区间端点均 HTTP 200。
- **个人使用**: 是。本地分析、个人原型可直接使用；响应须标注 ECB 参考汇率来源。
- **公开展示**: 有条件允许。可在公开产品中展示，但必须署名 "ECB reference rates"，且任何界面/元数据不得将其呈现为实时成交价；`status` 恒为 `REFERENCE`（历史回填为 `HISTORICAL`）。
- **商业再分发**: `UNKNOWN`。Frankfurter 为 ECB 数据再分发项目；ECB 参考汇率的商用再分发边界需在商用前复核 ECB 版权/再利用条款。**本文档与代码注释中禁止出现 "Frankfurter/ECB 可商用" 的表述。**
- 备注: 交叉盘（如 GBPUSD）由两条 ECB 欧元参考汇率推导；价格仍属参考汇率，`is_aggregated=false`，`note` 注明交叉盘推导方式。

### 3.2 ECB Data Portal / SDW

- **免费获取**: 是。门户开放；开放数据接口可匿名访问（精确数据集 API schema 本次未解析，标 UNKNOWN）。
- **个人使用**: 是，署名 ECB。
- **公开展示**: 有条件允许；署名与 ECB 再利用声明须保留；具体展示限制 UNKNOWN。
- **商业再分发**: `UNKNOWN`。ECB 资料受版权保护，商用再分发/转售须逐条核对 ECB 法律声明。
- 决策: V1.0 不直连；作为 Frankfurter 上游兜底与宏观收益率候选源预留接口。

### 3.3 Twelve Data

- **免费获取**: Basic 档注册即得 Key；本次无 Key 探测返回 401。
- **个人使用**: 是。Basic 面向个人/非商业试用。
- **公开展示**: **Basic 档不允许**。定价页静态文本原文: "Basic is not licensed for commercial use"。面向公众的产品（含本终端的公开部署）不得把 Basic 档作为数据源；公开展示须升级付费档并核对该档授权范围。
- **商业再分发**: Basic 明示禁止；付费档（Grow 及以上）按订购合同授权，合同条款以 Vendor 为准。
- 已核实配额（定价页静态文本）:
  - Basic: 8 请求/分钟，800 请求/天；
  - Grow: 55 请求/分钟，$29/月（月付）或 $24/月（年付）；
  - 付费阶梯月付: $49 / $79 / $99 / $149 / $229；Ultra: $329 / $499 / $999（年付折扣价同页列出）。
- 未核实项（无 Key 不可验，标 UNKNOWN）: 免费档可订阅品种清单（DXY、XAUUSD 是否在 Basic 内）、免费档历史深度、免费档可用 K 线周期、Basic 是否开放 WebSocket、各付费档日请求上限、免费档精确延迟分钟数。
- 决策: V1.0 不配置 Key；Provider 类可预留，但 `/providers/status` 与能力矩阵在无 Key 时显示 `UNAVAILABLE`，不产生任何行情响应。

### 3.4 FRED

- **免费获取**: 是。注册获取免费 API Key；无 Key 探测返回 400（见 §1.5）。
- **个人使用**: 是。
- **公开展示**: 有条件允许；惯例要求署名 Federal Reserve Bank of St. Louis / FRED；批量再分发与镜像条款本次未核实，标 UNKNOWN。
- **商业再分发**: `UNKNOWN`。商用前必须复核 FRED 使用条款；代码与文档不得宣称 "FRED 数据可自由商用"。
- 数据诚信要点:
  - `date`（观察日）与 `release_date`（发布日）分字段存储，永不混用（API_SPEC §macro/observations）；
  - 宏观序列发布后存在修订；`is_revised` 标记修订观测；需要历史口径时通过 vintage（realtime_start/end）取数；
  - 覆盖范围限于美国宏观；非美央行政策利率不在 FRED 内，不得用代理序列冒充。
- 候选系列映射（系列 ID 为 FRED 标准标识，实际观测需 Key 拉取后复核）:

| 指标 | FRED series_id | 频率 | 单位 |
|---|---|---|---|
| 美国 CPI（全部项目，SA） | `CPIAUCSL` | M | 指数 |
| PCE 价格指数 | `PCEPI` | M | 指数 |
| PCE（名义支出） | `PCE` | M | 十亿美元 |
| 非农就业 | `PAYEMS` | M | 千人 |
| 失业率 | `UNRATE` | M | % |
| 联邦基金有效利率 | `FEDFUNDS` | M | % |
| 联邦基金目标上限 | `DFEDTARU` | D | % |
| 联邦基金目标下限 | `DFEDTARL` | D | % |
| 10 年期国债收益率 | `DGS10` | D | % |
| 2 年期国债收益率 | `DGS2` | D | % |
| 实际 GDP（链式美元） | `GDPC1` | Q | 十亿美元 |
| 名义 GDP | `GDP` | Q | 十亿美元 |

### 3.5 CFTC COT

- **免费获取**: 是。公开批量文本与报告页，无 Key（§1.6）。
- **个人使用**: 是。
- **公开展示**: 是。美国政府公开作品；建议署名 CFTC Commitments of Traders；不得呈现为 CFTC 背书或建议。
- **商业再分发**: 公开作品性质；商用前仍须核对 CFTC 网站法律声明（细节 UNKNOWN）；本终端不转售原始持仓数据。
- 数据诚信要点: 周度频率；`report_date` = 持仓截止日（周二），`release_date` = 公开发布日（周五）；两类持仓口径（期货-only 与期货+期权合并）不可混算；`net_change_wow` 由相邻周净持仓计算，`net_percentile` 为内部统计量。

### 3.6 TraderMade

- **免费获取**: 页面提及 1 个月免费试用；持续免费档配额 UNKNOWN。
- **个人使用**: 试用范围内。
- **公开展示**: 生产公开展示须付费授权；试用档不得上线。
- **商业再分发**: 付费合同授权；企业档按法律实体与刷新频率定价（£149/月起，企业 £1,650/年起，定制报价）。
- 决策: 专业升级选项；V1.0 不购买、不接线。

### 3.7 exchangerate.host / Alpha Vantage（已评估但拒绝）

- **exchangerate.host**: 本次探测 301 跳转门户，免费 JSON 端点与条款均 UNKNOWN；不纳入 V1.0。
- **Alpha Vantage**: 免费档延迟 15 分钟，文档明示商用须 premium；免费日配额静态 HTML 未给出（UNKNOWN）；DXY 不直接提供。不纳入 V1.0。

## 4. 成本对比表（仅升级选项；V1.0 不购买任何付费档）

| 档位 | 组成 | 成本（本次核实口径） | 可解锁内容 | 授权边界 | V1.0 是否启用 |
|---|---|---|---|---|---|
| 0 元方案（默认） | Frankfurter（REFERENCE 日度 FX）+ CFTC COT（周度）+ DemoProvider（SIMULATED 仅演示） | 0 元 | 28 对日度参考汇率与周线聚合；COT 持仓；UI 全流程演示 | Frankfurter 公开显示须署名；不可标实时；商用再分发 UNKNOWN；Demo 数据不得进 live 响应 | **是，默认 `DATA_MODE=demo`；live 无 Key 时仅 Frankfurter + CFTC** |
| 低成本方案 A | FRED 免费 Key | 0 元（注册） | 美国宏观序列（CPI/PCE/非农/失业率/利率/收益率/GDP） | 署名 FRED；商用再分发条款待复核 | 预留；配置 Key 后启用 |
| 低成本方案 B | Twelve Data Grow | $29/月（月付）；$24/月（年付）；55 请求/分钟 | 延迟/日度外汇、金属、指数（以该档品种清单为准） | 付费合同授权；Basic 免费档禁止商用 | 预留升级；V1.0 不订阅 |
| 专业方案 | Twelve Data Pro/Ultra 阶梯；或 TraderMade 付费/企业档 | TD $149–$999/月；TraderMade £149/月起，企业 £1,650/年起或定制报价 | 实时/低延迟行情、WebSocket、更长历史、更多品种 | 商业合同授权；SLA 随档 | 否，非 V1.0 目标 |

> 注: 上表价格均来自 2026-12-02 抓取的 Vendor 定价静态页；Vendor 可随时调价，签约前以官方页面与合同为准。任何 `UNKNOWN` 项不得在销售/界面材料中改写为确定承诺。

## 5. 品种级数据方案

### 5.1 28 对外汇（API_SPEC §2.2 清单）

| 层级 | 源 | 周期 | 状态与标记 | 无数据时行为 |
|---|---|---|---|---|
| 首选 | Frankfurter | 原生 `1D`；`1W` 由完整 `1D` 聚合 | `REFERENCE`；`1W` 为 `is_aggregated=true, aggregated_from="1D"`；交叉盘由 EUR 参考汇率推导并在 `note` 注明 | 该对 `UNAVAILABLE`，`price=null`；列表视图省略并写入 `meta.warnings`；**禁止插值补 K 线** |
| 备选（升级） | Twelve Data（需 Key + 合规档位） | 按档 1m–1W | 按真实延迟标 `DELAYED`/`EOD`；`LIVE` 仅在供应商可验证实时流时使用 | Key 缺失/档位不覆盖 ⇒ 回退首选或 `UNAVAILABLE` |
| 兜底 | ECB SDW（预留） | D/M | `REFERENCE`/`HISTORICAL` | 未接通；Frankfurter 不可用时该对 `UNAVAILABLE` |

### 5.2 DXY（美元指数）

- **强制约束**: DXY 必须来自独立可验证源；**禁止用 28 对篮子加权合成值冒充 DXY**（ADR-0003 §6）。
- V1.0 状态: 未核实到零付费、可公开使用的独立 DXY 行情源 ⇒ `status=UNAVAILABLE`，`price=null`，能力矩阵 `timeframes=[]`。
- 可选内部派生指标: 若分析层需要展示美元强弱，只能命名为 **"USD Basket Strength"（美元篮子强度）**，基于 28 对对数回报计算，`is_aggregated=true`（派生），`note` 明确"非 ICE DXY 指数"；任何界面不得称其为 DXY。
- 解锁条件: 接入含 DXY 报价的付费档（TD 指数品种或 TraderMade 等）并核验授权后，方可提供真实 DXY。

### 5.3 XAUUSD（黄金现货）

- **强制约束**: 同上，禁止用汇率/篮子推导黄金价格；无真实馈源时 `UNAVAILABLE`。
- V1.0 状态: Frankfurter/ECB 不覆盖；免费档金属品种可用性未核实 ⇒ `UNAVAILABLE`，`price=null`。
- 解锁条件: 付费金属行情档（合约覆盖 XAU/USD）+ 授权核验。

### 5.4 宏观（CPI / PCE / 非农 / 失业率 / 政策利率 / 国债收益率 / GDP）

- 主源: FRED（§3.4 系列映射）；`FRED_API_KEY` 未配置时，`/macro/series` 各项 `status=UNAVAILABLE, requires_api_key=true`，观测端点返回空列表 + `meta.status=UNAVAILABLE` + warning（API_SPEC §macro 规则）。
- 口径纪律: 观察日 ≠ 发布日；修订标记保留；非美政策利率无候选源时留空，不得代理填充。

### 5.5 CFTC COT 持仓

- 主源: CFTC 公开批量 `FinFutWk.txt`（金融期货，期货-only）；合并口径文件另案解析，不与期货-only 混算。
- 覆盖币种: CAD、CHF、GBP、JPY、EUR、AUD、NZD、MXN 等文件内品种；文件未覆盖的币种在 COT 视图中 `UNAVAILABLE`。
- 频率: 周度；报告日与发布日分字段；`net_change_wow` 周度差分；`net_percentile` 内部分位数。

## 6. V1.0 模式结论与解锁清单

### 6.1 默认模式

- `DATA_MODE=demo`（默认）: 全量行情/宏观/COT 仅由 **DemoProvider** 提供，所有载荷 `is_simulated=true, status=SIMULATED`；前端持续展示 "SIMULATED DATA" 横幅。Demo 数据**永不进入** `DATA_MODE=live` 响应。
- `DATA_MODE=live` 且无任何 Key:
  - 启用: Frankfurter（28 对，`REFERENCE`）；CFTC COT（可达时 `REFERENCE`/周度）；
  - 其余: Twelve Data、FRED、DXY、XAUUSD 全部 `UNAVAILABLE`；DXY/XAUUSD `price=null`；
  - 禁止行为: 不得把 Frankfurter 标 `LIVE`；不得插值造盘中 K 线；不得合成 DXY/金价；不得把免费额度表述为商用授权。

### 6.2 "解锁什么 → 需要哪个 Key / 动作" 清单

| 目标能力 | 解锁条件 | 解锁后状态预期 |
|---|---|---|
| 美国宏观序列（CPI/PCE/非农/失业率/基金利率/国债收益率/GDP） | 配置 `FRED_API_KEY` 并核验系列可读 | `DELAYED`/`EOD`（按发布频率），观测带 `release_date` 与修订标记 |
| 低延迟外汇/金属/指数（含潜在 XAUUSD、DXY） | 配置 `TWELVE_DATA_API_KEY` + 持有合规付费档；核验品种清单与授权 | 按档 `DELAYED`/`EOD`/`LIVE`；WebSocket 可用性按档确认 |
| 实时/低延迟多品种 + WS 推送 | TraderMade 或 TD 高档商业合同 | 合同授权后按馈源标 `LIVE`/`DELAYED` |
| 真实 DXY 行情 | 含 ICE DXY 报价的授权馈源（付费） | 独立 `provider`，禁止合成 |
| 真实 XAUUSD 行情 | 含现货金属报价的授权馈源（付费） | 独立 `provider`，禁止推导 |
| 非美央行政策利率（ECB/BOJ/BOE 等） | V1.0 无候选零付费源；留待后续供应商评估 | 未解锁前 `UNAVAILABLE` |

### 6.3 未决与风险登记

1. Frankfurter 公共实例书面配额与 ECB 商用再分发条款: UNKNOWN，商用部署前法务复核。
2. Twelve Data 免费档品种清单（DXY/XAUUSD）、历史深度、WS 开放范围: UNKNOWN，需 Key 实测。
3. FRED 批量再分发条款与日配额: UNKNOWN，注册后核对账户文档。
4. CFTC 长历史归档路径: 本次仅确认近期周度批量文本；历史回填窗口见 `DATA_ARCHITECTURE.md` §5。
5. ECB SDW 数据集 API 精确 schema: 本次门户可达、接口未解析；预留适配位。


### 6.4 实机核验记录（2026-12-02，配置真实 Key 后）

| 项 | 结果 | 证据 |
|---|---|---|
| Twelve Data 免费档额度 | 8 credits/min、800/day；超限返回 429，响应体明确写 "10 API credits were used, with the current limit being 8" | `twelvedata.com/pricing` + 实请求 |
| FX 日内 K 线 | 通过（`EURUSD 1h` 返回 OHLC，`status=DELAYED`，`volume=null`） | `GET /api/v1/market/candles?symbol=EURUSD&timeframe=1h` |
| XAUUSD 现货 | 通过（`XAU/USD` 报价约 3608，`status=DELAYED`） | `GET /api/v1/market/quote?symbol=XAUUSD` |
| DXY | **不可用**：`/quote?symbol=DXY` 返回 404，`symbol_search` 也无该指数；免费档不提供 | 直接调用供应商 API |
| FRED | 通过（12 条序列可读，CPIAUCSL 最新观测 2026-10） | `GET /api/v1/macro/observations?series_id=CPIAUCSL` |
| CFTC | 本机网络访问 `cftc.gov` 与 `publicreporting.cftc.gov` 均 403，非代码问题 | `curl` 直连 |
| 客户端限流 | 已实现令牌桶（默认 8/min）+ 55s 报价缓存 + 429 `Retry-After` 退避，避免免费额度被仪表盘轮询打爆 | `backend/app/providers/twelvedata.py` |
| 密钥泄漏防护 | 供应商错误信息不再包含请求 URL（原实现会把 `apikey` 带进 `/providers/status`），仅保留 `HTTP <code>` | 同上，`_request()` |

**结论**：免费档可支撑“延迟日内 FX + XAUUSD + FRED 宏观”的真实数据链路；DXY 必须等具备 ICE 指数授权的数据源，V1.0 继续如实显示 `UNAVAILABLE`，不以任何合成值替代。
