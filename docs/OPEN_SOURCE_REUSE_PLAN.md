# OPEN_SOURCE_REUSE_PLAN.md — FX Intelligence Terminal V1.0 开源复用计划

Owner: A1 (Open-source researcher)
Status: Plan derived from `OPEN_SOURCE_AUDIT.md` (audit date 2026-12-02)
Audit baseline: frozen stack — React 18 + TypeScript + Vite + Tailwind + TanStack Query + Zustand + lightweight-charts + Apache ECharts + react-grid-layout; FastAPI + SQLAlchemy 2 + Pydantic v2 + pandas/numpy/scipy + APScheduler; SQLite (default) / PostgreSQL (optional); Docker Compose + uvicorn single port.

本计划只回答三件事：**哪些直接采用、哪些只借鉴、哪些自研**；并给出许可证风险与维护成本结论。版本号以后端 `backend/requirements.txt` 冻结值为准；前端精确版本由 A5 在 `frontend/package.json` 脚手架时锁定，本文记录大版本与选型依据。

---

## 1. 直接采用的依赖清单（A 级）

### 1.1 后端量化与运行时（已冻结于 requirements.txt）

| 依赖 | 冻结版本 | License | 引入理由（对应需求） | 替代方案（已否决） | 维护风险 |
|---|---|---|---|---|---|
| pandas | 2.2.3 | BSD-3-Clause | 量化层 DataFrame 容器；时间对齐、rolling 窗口、NaN 预热处理；相关性/波动率/指标的输入输出载体 | Polars（40,635★ MIT，规模不需要，见 AUDIT §3.4） | 低–中：2.x 偶有 API 弃用；与 numpy 配对升级 |
| numpy | 2.2.1 | BSD-3-Clause | 向量化运算、统计基元；pandas/scipy 底层依赖 | 无实际替代 | 低：2.x ABI 曾影响下游，随 pandas 一起验 |
| scipy | 1.15.0 | BSD-3-Clause | Spearman 秩相关、统计分布备选；相关性模块按 ADR-0005 在对数收益上计算 | statsmodels（建模非目标，AUDIT §3.8） | 低：核心子模块稳定；镜像按需安装 |
| APScheduler | 3.11.0 | MIT | 定时刷新行情/宏观/COT 快照；服务层调度 | Celery/RQ（需消息队列，违反模块化单体与单端口约束） | 低：3.x 长期稳定；不引入 4.x 预览 |
| FastAPI | 0.115.6 | MIT | API 路由、Pydantic 校验、WebSocket 挂载 | Express/Node（栈不兼容，见 TraderMade 样例分析） | 低：小版本跟随 |
| SQLAlchemy | 2.0.36 | MIT | ORM 模型与会话；SQLite/PostgreSQL 切换 | 原生 SQL 拼接（可维护性差） | 低：2.0 风格已冻结 |
| Pydantic / pydantic-settings | 2.10.4 / 2.7.0 | MIT | 请求/响应模型、设置校验 | 无 | 低：v2 已锁定 |
| httpx | 0.28.1 | BSD-3-Clause | Provider 层同步/异步 HTTP 客户端，超时/重试承载 | requests（异步衔接差） | 低 |
| websockets | 14.1 | BSD-3-Clause | `/ws/market`、`/ws/dashboard` 推送 | Socket.IO（额外协议与服务端组件） | 低 |
| uvicorn[standard] | 0.34.0 | BSD-3-Clause | 单端口 ASGI 服务，托管 API + 前端静态产物 | gunicorn + 多 worker（V1.0 单进程足够） | 低 |
| python-dotenv | 1.0.1 | BSD-3-Clause | `.env` 本地配置加载 | 无 | 低 |

### 1.2 前端图表 / 布局（A 级，冻结栈内）

| 依赖 | 大版本（脚手架锁定精确版） | License | 引入理由 | 替代方案（已否决） | 维护风险与义务 |
|---|---|---|---|---|---|
| lightweight-charts | v5.x（证据：OpenTerminal 锁定 ^5.0.0；上游 master 2026-11-11 活跃，18,053★） | Apache-2.0 + **署名义务** | K 线/柱/面积/成交量/指标叠加；canvas 大数组性能；hover 图例 | Highcharts Stock（生产商业授权，见 TraderMade README）；Plotly.js（重于 ECharts）；Recharts（SVG，不适合价格序列） | 中：5.x API 有迁移成本；**必须**在用户可见页面保留 TradingView 署名与 `https://www.tradingview.com/` 链接，或启用 `attributionLogo`；保留 LICENSE/NOTICE |
| apache echarts | v5.x（上游 67,851★ Apache-2.0；最近 tag 2026-05-13） | Apache-2.0 | 相关性/强弱热力图、条形/雷达、仪表盘；多图联动与时间轴同步 | Plotly.js（MIT 但更重，ADR-0004 否决）；Recharts（热力图能力弱） | 中：观察 2026-05 后发布节奏；包体积走路由懒加载；保留 LICENSE/NOTICE |
| react-grid-layout | v1.5.x（22,501★ MIT；master 2026-11-01） | MIT | 工作区部件拖拽/缩放/增删；布局序列化持久化到 `workspace_layouts` | dnd-kit 自研网格（成本高，C 级备选） | 低：1.x 稳定；布局 JSON 需版本字段以便迁移 |
| TanStack Query | v5.x（与 OpenTerminal 同代 ^5.64 线索） | MIT | 服务端状态缓存、失效、后台刷新；前端不直连上游厂商 | Zustand 承担服务端状态（定位混淆） | 低：v5 稳定 |
| Zustand | v5.x（线索 ^5.0.3） | MIT | UI 状态、工作区状态、部件开合 | Redux（样板过重） | 低 |

### 1.3 引入规则
- 所有 A 级依赖进锁文件（pip-tools / package-lock），禁止浮动 `latest`。
- 每次升级先跑 `backend/tests` 与前端构建；破坏性变更走 ADR 变更记录。
- 新增任何第三方依赖前，先在本计划登记：用途、License、替代方案、风险；未登记不进 `requirements.txt` / `package.json`。

---

## 2. 只借鉴的项目与借鉴点（B / C 级）

### 2.1 B 级 — 可抽取局部组件、原语或设计

| 项目 | 级别 | 借鉴点 | 落地位置 | 边界（不照搬什么） |
|---|---|---|---|---|
| OpenTerminal（ErTasselli/OpenTerminal, MIT, 2,510★） | B | ① 部件化工作区增删/拖拽/本地持久化交互；② 符号检索命令面板思路；③ 多数据源自动回退链，单 provider 故障不拖垮整页；④ 图表 hover 图例同时展示 OHLC 与各激活指标值的信息层级 | 前端工作区编辑器、符号检索入口；后端 ProviderManager 回退与降级（与 ADR-0003 同向） | 不引入 Next.js 15/React 19/Express 代码；不复用其美股/期权链/新闻/组合跟踪域模型；其 SQLite 组合跟踪表与本项目 schema 无关 |
| TanStack Table（MIT, 28,673★） | B | headless 表格原语：排序、过滤、列显隐、分页逻辑，样式完全自绘 | 观察列表、相关性表、宏观/COT 表（A5 按页面复杂度决定是否引入） | 不绑定其默认样式；不做 AG Grid 式重型企业表格 |
| shadcn/ui（MIT, copy-in, 129,696★） | B | Dialog / Drawer / Tooltip / Popover / Select / Form 等基于 Radix 的组件源码，拷入本仓后本地改 | 设置面板、部件配置、关于/署名页 | 不是 npm 运行时依赖；不整站照搬默认主题；拷贝时逐组件保留 MIT 版权头；Radix 原语的许可证随其包声明核查 |

### 2.2 C 级 — 只参考架构与信息层级，不引入代码

| 项目 | 级别 | 借鉴点 | 备注 |
|---|---|---|---|
| TraderMade Terminal（MIT 仓 / Highcharts 商用样例, 0★） | C | ① WS tick 驱动成形 K 线、收盘后用 REST 校正为已收盘 K 线的数据流；② 观察列表涨跌榜与“货币/金属/能源/指数/股票”分页组织；③ 品牌与主题走 `.env` 配置 | 图表层不跟 Highcharts；后端不跟 Express；其 0 star 样例代码不做模板复制 |
| VisualHFT（Apache-2.0, 1,228★, .NET 10） | C | 高密度监控终端的面板密度、实时状态与告警信息层级 | .NET/C# 栈不兼容，仅作布局密度参考 |
| dnd-kit（MIT, 17,892★） | C | 指针拖拽/列表排序原语的交互模式；V1.0 工作区网格已由 react-grid-layout 覆盖 | V1.0 不预置；若观察列表手动排序成为明确需求，再以 B 级重新评估 |

### 2.3 借鉴代码的合规动作
- 从 MIT/BSD/Apache 项目复制任何代码片段：保留原始版权声明与许可证文本，在源码头或 `NOTICES.md` 登记来源仓库与版本。
- 仅参考思路（布局、数据流、信息层级）不构成版权复制，但设计文档中注明参考来源。
- AGPL / Commons Clause / 未澄清许可证项目：**只读思路，不抄代码**。

---

## 3. 完全自研的部分及原因

下列能力不使用现成开源组件，由本项目代码实现；理由同时记录在 ADR 与量化/架构文档中。

| 自研模块 | 位置 | 自研原因 | 关键约束 |
|---|---|---|---|
| Provider 抽象层 | `backend/app/providers/` | 各上游（Frankfurter、FRED、CFTC、TwelveData、DXY/XAUUSD、demo）响应结构差异大，需要统一归一化为 `Quote` / `CandleSeries` 并携带完整 `Provenance`（provider、周期、状态、是否模拟、是否聚合、时间戳、license）；现成 SDK 绑定单一厂商，无法表达多源回退与数据质量分级 | 接口与实现分离；超时/重试/退避/健康标志封装在 ProviderManager；一个 provider 故障只降级自身部件 |
| 数据状态模型（LIVE > DELAYED > EOD > REFERENCE > HISTORICAL / SIMULATED / UNAVAILABLE） | `backend/app/core/` + API 信封 | 数据诚实性是产品核心定位；状态继承规则（派生序列继承最弱输入、`is_aggregated`）与四态前端渲染（loading/empty/error/unavailable）无通用开源实现可套用 | 与 `docs/API_SPEC.md §5` 一致；模拟数据必须打红色 SIMULATED 横幅 |
| 八币强弱 WLS 模型 | `backend/app/quant/strength.py` | ADR-0005 已冻结：log-return 模型 `r(A/B)=S_A−S_B+ε`，按时间戳加权最小二乘估计，约束 `ΣS=0`；反向报价对先取倒数再取对数；权重反映数据质量。通用强弱表多为简单平均，违反约束且重复计数 | 纯函数、无 I/O；输出含 `confidence/sample_size/quality/constraint_sum`；<12 对标记 LOW；固定样本单测 |
| 相关性模型（对数收益、UTC 对齐、inner join、最小重叠、窗口化） | `backend/app/quant/correlation.py` | 价格水平相关对非平稳序列是伪回归；开源指标库不提供本项目口径的对齐与重叠校验 | Pearson + Spearman；窗口 20/50/100/200/自定义；最小重叠默认 30；禁止用价格直接算相关 |
| 波动率模型（ATR 价格单位与百分比、HV 年化、横截面百分位） | `backend/app/quant/volatility.py` | 不同货币对 pip 约定不同，需可比口径；年化因子按周期区分（252/52/12）；百分位在自身历史与横截面两个维度计算 | Wilder 平滑；无前瞻；固定样本测试 |
| 技术指标（EMA/SMA/RSI14 Wilder/MACD12-26-9/ATR14 Wilder/BOLL20,2σ） | `backend/app/quant/indicators.py` | 口径可控、无外部约定歧义；预热期 NaN 处理显式禁止前向填充；见 AUDIT §3.5 对 TA-Lib 的排除理由 | 每个指标固定样本单测；只读 t 之前数据，无居中窗口、无负向 shift |
| 状态徽章体系 | 前端组件 + API `meta.status` | 数据状态到 UI 徽章/横幅的映射是本产品信任界面的核心，需与 DESIGN_TOKENS 语义色严格绑定（绿/红只用于价格方向） | 四态显式渲染；徽章随部件数据来源更新 |
| 工作区布局序列化与恢复 | 前端 store + `workspace_layouts` 表 | 两版布局（Professional Terminal 深色高密度 / Modern Dashboard 卡片式）共享同一数据层与组件；布局 JSON 需带版本号以便迁移 | 业务逻辑不随布局重复；rgl 只做网格，序列化自研 |
| 标准响应信封与错误模型 | `backend/app/api/` | 统一 `{data, meta, status}` 信封与错误码；上游厂商错误映射为本项目状态 | 前端只消费 `/api/v1` 与 WS，不持有任何厂商 key |
| 关注列表与部件编排 | 前端 store + `watchlists*` 表 | 与本项目工具域（跨资产观察、部件组合）紧耦合；通用看板库不理解 Provenance 与状态徽章 | 本地/持久化分层清晰 |
| 宏观 / COT 归一化 | `backend/app/providers/` + `macro_*` / `cot_positions` 表 | FRED/CFTC 原始结构各异；观测日期与发布日期分离，支持按发布日期过滤 | 无前瞻：宏观序列保留 observation date 与 release date |

### 3.1 明确不做（V1.0 非目标，因此不引入对应开源栈）
- 策略回测/参数寻优平台 → 不引入 vectorbt、backtesting.py（后者另涉 AGPL）。
- ML 预测/时序建模 → 不引入 statsmodels 建模栈、不引入重型 ML 框架。
- 多租户认证、消息队列、微服务、自动交易 → 不引入对应生态。
- 浏览器内复杂拖拽排序（V1.0）→ 不预置 dnd-kit。

---

## 4. 许可证风险矩阵

| 许可证类型 | 代表项目（本次审计） | 商用/分发 | 修改与再分发 | 传染性/附加义务 | 本项目处置 |
|---|---|---|---|---|---|
| MIT | Polars、Plotly.js、Recharts、TanStack Table、react-grid-layout、shadcn/ui、dnd-kit、TanStack Query、Zustand、FastAPI、SQLAlchemy、APScheduler 等 | 允许 | 允许，保留版权声明 | 无传染性；保留 LICENSE 与版权声明 | ✅ 可用；源码拷贝同样保留声明 |
| BSD-2-Clause | TA-Lib Python | 允许 | 允许，保留声明与免责 | 无传染性；不得用作者名义背书 | ✅ 条款清晰；本项目未采用该库，仅登记 |
| BSD-3-Clause | pandas、NumPy、SciPy、TA-Lib C、httpx、uvicorn、websockets、python-dotenv、statsmodels | 允许 | 允许，保留声明；禁止用冠名背书 | 无传染性 | ✅ 可用 |
| Apache-2.0 | Lightweight Charts、Apache ECharts、VisualHFT | 允许 | 允许；须保留 LICENSE、NOTICE、修改说明 | 专利授权条款；NOTICE 须随分发 | ✅ 可用；保留 LICENSE/NOTICE；**Lightweight Charts 附加 TradingView 署名 + 链接义务** |
| Apache-2.0 + Commons Clause | vectorbt | 受限：不得销售以其功能为实质价值的产品/服务（含托管/咨询） | 同 Apache，但叠加销售禁止 | Commons Clause 非 OSI 认证；对商业化分发构成灰色约束 | ❌ V1.0 不引入；未来商业化前须法务复核 |
| AGPL-3.0 | backtesting.py、tradoor | 网络交互即触发源码披露义务 | 修改须开源衍生作品 | **强传染性**：嵌入分发会污染本终端整体许可 | ❌ 禁止嵌入；如确需调用，只能作为独立进程隔离且不并入分发产物 |
| 混合协议（社区 MIT / 企业商业） | AG Grid | 社区包 MIT；企业功能（分组/透视/集合过滤/主从/范围导出等）需商业授权 | 企业模块受商业合同约束 | 误用企业包即侵权 | ❌ 不引入；依赖清单禁止出现 `ag-grid-enterprise` |
| CC-BY-NC / 非商业条款 | 本次审计未命中；若后续素材/库出现 | ❌ 不可商用 | — | 署名 + 非商业 | ❌ 一律不进入分发产物 |
| NOASSERTION / 无 LICENSE | profitmaker、OpenTrade、TradeBobbyTerminal、若干 CurrencyPulse/Gold 小仓 | 权利状态不明 | 不明 | 默认“保留所有权利”，无授权即不可复用 | ❌ 不采用；待官方明确许可证后再评估 |
| 404 / 上游不可达 | twopirllc/pandas-ta | 无法确认 | 无法确认 | 安全补丁与 issue 响应无保障 | ❌ 不依赖；仅跟踪活跃分叉线索 |

### 4.1 合规动作清单
1. 仓库根目录维护 `NOTICES.md`（或 About 页）：列出所有 A/B 级依赖、版本、License、来源仓库链接。
2. 前端打包产物中保留各依赖 LICENSE 文本；Lightweight Charts 署名链接在图表或关于页可见。
3. 后端 `requirements.txt` 每一项可对应到本计划 §1；新增依赖先补许可证核查。
4. 法务红线：AGPL 代码不进同一分发产物；Commons Clause 组件不用于对外售卖的功能；NOASSERTION 不引入；CC-BY-NC 素材不进 UI/文档分发。
5. 代码片段拷贝：文件头标注原始版权与许可证；仓库 `NOTICES.md` 登记出处 commit/版本。

---

## 5. 未来维护成本评估

### 5.1 直接采用依赖的维护画像

| 依赖 | 发布/升级频率 | 破坏性变更风险 | 替代方案储备 | 观察要点 |
|---|---|---|---|---|
| pandas | 高（月度小版本、年度大版本） | 中：2.x 弃用 API；大版本偶有行为调整 | Polars（仅规模上来后评估） | 与 numpy/scipy 配对升级；量化层固定样本测试兜底 |
| numpy | 高 | 中：2.x ABI 影响 C 扩展下游 | 无现实替代 | 跟随 pandas 节奏 |
| scipy | 中–高 | 低–中：子模块 API 稳定 | statsmodels（仅建模需求） | 只依赖统计/分布子模块 |
| FastAPI / uvicorn / Pydantic | 中 | 低–中：Pydantic v2 已隔离 v1 迁移 | 无 | 小版本跟随；OpenAPI 回归 |
| SQLAlchemy | 中 | 低：2.0 风格已冻结 | 无 | 避免遗留 1.x 查询写法 |
| APScheduler | 低–中 | 低：3.x 稳定 | Celery（需队列，不符合单体） | 不跟 4.x 预览 |
| lightweight-charts | 中 | 中：4→5 API 有迁移；v5 持续迭代 | Highcharts（商业，排除）；自研 canvas（成本极高，不现实） | 锁定大版本；跟踪署名义务是否变化；图表渲染回归 |
| ECharts | 中（本次观察到 2026-05 后无新 tag，需复核） | 中：5.x 内部演进；主题/渲染配置偶有调整 | Plotly.js（MIT 备用，但更重） | 每季度查 release 与 open issues；热力图/联动用例有快照测试 |
| react-grid-layout | 低（1.x 长期维护） | 低 | dnd-kit + 自研网格（仅极端定制需求） | 布局 JSON 版本化；React 18 兼容 |
| TanStack Query / Zustand | 中 | 低–中：大版本迁移有指南 | SWR / Redux Toolkit（无紧迫需要） | 跟随 v5 小版本 |
| TanStack Table（B 级，如引入） | 中 | 低–中：v8 headless API 稳定 | 原生 table + Tailwind | 引入时再评估版本 |
| shadcn/ui 拷贝组件 | 上游 CLI 持续更新 | 低–中：源码已在本地，升级靠手动比对 | Radix 原语直接组装 | 拷贝组件登记来源版本；本地修改记录在案 |

### 5.2 被排除组件的再评估触发条件
- **Polars**: 单表行数达到千万级、pandas 内存/耗时成为瓶颈时，单独立项做迁移验证。
- **TA-Lib**: 指标清单扩展到成套经典指标（Stoch/ADX/OBV/Ichimoku 等）且自研对账成本过高时，评估 wheel 安装与口径差异。
- **statsmodels**: V2 引入宏观时序建模、显著性检验或回归诊断时。
- **vectorbt / backtesting.py**: 产品定位扩展到回测平台时；且 backtesting.py 须先解决 AGPL 隔离问题，vectorbt 须先法务确认 Commons Clause 边界。
- **Plotly.js / Recharts / AG Grid**: 仅当 ECharts 热力图或表格能力出现明确短板时重新选型；AG Grid 企业功能须先取得商业授权。
- **dnd-kit**: 观察列表手动排序成为明确 UX 需求时，由 C 升 B 评估。

### 5.3 维护节奏建议
1. **每季度**: 复查 A 级依赖上游 release、open issues、archived 状态；记录到本计划附录。
2. **每次大版本升级**: 跑后端全量测试 + 前端构建 + 关键图表/布局人工走查；更新 `NOTICES.md` 版本。
3. **依赖新增门禁**: 新依赖必须过“真实性 → License → 维护活跃度 → 栈衔接 → 替代方案”五步，结论回写 AUDIT 与本计划。
4. **供应链观察**: 关注 npm/PyPI 包名劫持与所有权变更；锁文件 + 哈希校验；shadcn 拷贝组件定期比对上游安全补丁。

---

## 6. 决策汇总（一页纸）

- **直接采用（A）**: pandas 2.2.3、numpy 2.2.1、scipy 1.15.0、APScheduler 3.11.0、FastAPI 0.115.6、SQLAlchemy 2.0.36、Pydantic 2.10.4、httpx 0.28.1、websockets 14.1、uvicorn 0.34.0；lightweight-charts v5（Apache-2.0，署名义务）、echarts v5（Apache-2.0）、react-grid-layout v1.5（MIT）、TanStack Query v5（MIT）、Zustand v5（MIT）。
- **部分复用（B）**: TanStack Table（headless 表格原语，按需）、shadcn/ui（copy-in 组件）、OpenTerminal（工作区/回退链/图例交互借鉴，MIT 保留声明）。
- **仅借鉴（C）**: TraderMade Terminal（WS 成形 + REST 校正数据流）、VisualHFT（高密度面板层级）、dnd-kit（拖拽交互模式，V1.0 不引入）。
- **自研**: Provider 抽象与 Provenance、数据状态模型、八币强弱 WLS、相关性/波动率/指标纯函数、状态徽章、布局序列化、响应信封、关注列表、宏观/COT 归一化。
- **排除（D）**: Polars、TA-Lib(Py/C)、vectorbt（Commons Clause）、pandas-ta（上游 404）、statsmodels、backtesting.py（AGPL）、Plotly.js、Recharts、AG Grid（混合协议）、tradoor（AGPL）、Freox/Gold Dashboard/CurrencyPulse/Macro Dashboard 小仓（无 canonical 或证据不足）、NOASSERTION 仓库。
