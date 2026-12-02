# OPEN_SOURCE_AUDIT.md — FX Intelligence Terminal V1.0 开源项目审计

Owner: A1 (Open-source researcher)
Status: Audit complete, decisions feed `OPEN_SOURCE_REUSE_PLAN.md`
Audit date: 2026-12-02 (Asia/Shanghai)
Scope: Direction A (terminal / dashboard), Direction B (Python quant components), Direction C (frontend charts / tables / layout).
Frozen stack (audit baseline, NOT re-litigated): React 18 + TypeScript + Vite + Tailwind + TanStack Query + Zustand + lightweight-charts + Apache ECharts + react-grid-layout; FastAPI + SQLAlchemy 2 + Pydantic v2 + pandas/numpy/scipy + APScheduler; SQLite (default) / PostgreSQL (optional); Docker Compose + uvicorn single port.

---

## 1. 方法说明

### 1.1 检索方式
1. **GitHub Search API** (`api.github.com/search/repositories`): 按候选名与通用方向词（open source trading terminal、FX dashboard、macro dashboard、currency strength meter、gold dashboard、freox、CurrencyPulse 等）检索，按 stars 排序，取前 4–5 条。
2. **GitHub Core API** (`api.github.com/repos/{owner}/{repo}`): 对已知 owner/repo 拉取 `stargazers_count / forks_count / pushed_at / created_at / license.spdx_id / archived / open_issues_count / language / size`。
3. **HTML 兜底通道**（Core 额度耗尽时使用，不消耗 API 配额）:
   - 仓库页 `github.com/{repo}` 内嵌 JSON 含 `stargazerCount`、`license.spdxId`、`isArchived`、`defaultBranch`;
   - 提交页 `github.com/{repo}/commits/{branch}` 内嵌 ISO 日期（取首条去重值作为最近活动证据）;
   - `raw.githubusercontent.com/{repo}/{branch}/{LICENSE,...}` 读取许可证头部原文，核对 GitHub 许可证检测结果。
4. **README / package.json / requirements 观察**: 读取前端 `package.json` 依赖、后端 README 安装说明，判断技术栈衔接度与构建要求。

### 1.2 验证时间与限流局限
- 审计时间窗：2026-12-02；所有 star / 提交时间 / License 均为该时点抓取值，属快照数据，后续会漂移。
- 未认证 GitHub Core API 限额 60 次/小时；本次出口 IP 为共享代理池，多个出口 IP 已耗尽配额，导致部分仓库 Core API 返回 403。此类仓库改走 HTML + raw LICENSE 兜底；凡兜底仍取不到的字段，记 `UNVERIFIED`，不做估算。
- Search API 限额 10 次/分钟，同样受共享 IP 影响，个别查询返回 403；对应结论在 §6「未能验证清单」中明示。
- 未做仓库克隆与 CI 跑通；测试覆盖、Dockerfile 质量、深层 issue 倾向仅基于 README / 目录结构 / 文件存在性判断，已在各条结论中标注证据强度。
- License 字段优先采用 GitHub 检测的 SPDX ID；当 GitHub 报 `NOASSERTION` 时，以 raw LICENSE 原文为准并在备注中拆解混合条款。

### 1.3 分级定义
| 级别 | 含义 | 落地动作 |
|---|---|---|
| **A** | 可直接集成：协议允许复用、技术栈可衔接、维护活跃、与冻结选型一致 | 进入依赖清单，按冻结版本引入 |
| **B** | 可复用部分组件 / 设计：主体不可直接集成，但有明确可借鉴的模块、布局、数据流或原语 | 抽取局部思路或 headless 原语，不整体继承框架 |
| **C** | 只借鉴架构思路：域相关但栈不兼容 / 定位不同，仅参考信息层级、故障隔离、回退链等设计 | 不引入代码，写入设计参考 |
| **D** | 不采用：协议风险、已失效、WIP、与 V1.0 非目标冲突或证据不足 | 排除出依赖清单，记录排除理由 |

---

## 2. 主表（证据快照，2026-12-02）

| # | 项目 | 仓库地址 | 技术栈 | License | 最近提交/活动 | Stars | 可复用内容 | 证据 | 决定 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | pandas | https://github.com/pandas-dev/pandas | Python, DataFrame | BSD-3-Clause | 2026-11-29 (main) | 50,705 | 量化层 DataFrame 容器、时间序列对齐、rolling 窗口 | Core API: stars/pushed_at/license/archived=false；raw LICENSE 核对 BSD 条款 | **A** |
| 2 | NumPy | https://github.com/numpy/numpy | Python, array/numeric | BSD-3-Clause（raw LICENSE 核对；GitHub 检测 NOASSERTION） | 2026-11-27 (main) | 33,590 | 向量化运算、NaN 处理、统计基元 | HTML 内嵌 stargazerCount；raw LICENSE.txt 头部 BSD 再分发条款 | **A** |
| 3 | SciPy | https://github.com/scipy/scipy | Python, scientific | BSD-3-Clause | 2026-11-27 (main) | 15,275 | 统计分布、秩相关（Spearman）、插值等备选 | Core/HTML: stars/license BSD-3-Clause/archived=false；raw LICENSE.txt 核对 | **A** |
| 4 | Polars | https://github.com/pola-rs/polars | Rust + Python 绑定 | MIT | 2026-11-30 (main) | 40,635 | 大表并行查询（V1.0 不需要） | Core API: MIT/archived=false/语言 Rust | **D** |
| 5 | TA-Lib Python | https://github.com/TA-lib/ta-lib-python | Python 绑定 numpy | BSD-2-Clause | 2026-10-15 (master) | 12,452 | 技术指标库（V1.0 指标已自研，见 ADR-0005） | HTML: stars/BSD-2-Clause；README: ≥0.6.5 起含二进制 wheel、≥0.8.3 静态链接 C 库 | **D** |
| 6 | TA-Lib C | https://github.com/TA-lib/ta-lib | C | BSD-3-Clause | 2026-11-28 (main) | 1,754 | TA-Lib Python 的底层 C 核心 | HTML: stars/BSD-3-Clause/archived=false | **D** |
| 7 | vectorbt | https://github.com/polakowo/vectorbt | Python, 向量化回测 | Apache-2.0 **+ Commons Clause v1.0**（GitHub NOASSERTION） | 2026-10-28 (master) | 10,001 | 回测/参数扫描（V1.0 非目标） | raw LICENSE.md 原文：“Apache 2.0 with Commons Clause”，禁止转售衍生产品 | **D** |
| 8 | pandas-ta | https://github.com/twopirllc/pandas-ta | Python/pandas 指标 | UNVERIFIED（仓库 HTTP 404） | UNVERIFIED | UNVERIFIED | 指标参考（原仓库已不可达） | 仓库页 404；main/master README 均 404；仅见第三方 fork `xgboosted/pandas-ta-classic` 494★ MIT 2026-11-27 | **D** |
| 9 | statsmodels | https://github.com/statsmodels/statsmodels | Python, 统计建模 | BSD-3-Clause | 2026-11-29 (main) | 11,778 | 回归/时序模型（V1.0 仅 WLS 强弱与相关系数，不需要） | HTML: stars/BSD-3-Clause；raw LICENSE.txt 核对 | **D** |
| 10 | backtesting.py | https://github.com/kernc/backtesting.py | Python, 回测框架 | **AGPL-3.0** | pushed 2026-08-05；master 首屏 2026-04-28 | 9,333 | 策略回测（V1.0 非目标） | Core API: AGPL-3.0/archived=false；AGPL 传染性条款不得嵌入闭源分发 | **D** |
| 11 | Lightweight Charts | https://github.com/tradingview/lightweight-charts | TypeScript, canvas K 线 | Apache-2.0（**附署名要求**，见 §3.11） | 2026-11-11 (master) | 18,053 | K 线/柱线/面积/成交量/指标叠加、hover 图例 | HTML: stars/Apache-2.0；README LICENSE 段：须在用户可见页面标注 TradingView 并链接 tradingview.com，或用 `attributionLogo` | **A** |
| 12 | Apache ECharts | https://github.com/apache/echarts | TypeScript, canvas/SVG | Apache-2.0 | 最近 tag/提交 2026-05-13 (master) | 67,851 | 相关性/强弱热力图、柱状、仪表盘、多图联动 | HTML: stars/Apache-2.0/archived=false；tags/releases 页最新 2026-05-12/13 | **A**（观察发布节奏） |
| 13 | Plotly.js | https://github.com/plotly/plotly.js | JavaScript, 声明式图表 | MIT | 2026-10-20 (main) | 18,395 | 热力图/统计图备选 | Core API: MIT/archived=false；ADR-0004 已以“重于 ECharts”为由否决 | **D** |
| 14 | Recharts | https://github.com/recharts/recharts | React, SVG 图表 | MIT | 2026-11-27 (main) | 27,853 | 简单折线/柱状备选 | HTML: stars/MIT/archived=false；不在冻结图表栈内 | **D** |
| 15 | AG Grid | https://github.com/ag-grid/ag-grid | TypeScript, 数据表格 | **NOASSERTION**：社区包 MIT，企业包商业授权 | 2026-11-30 (latest) | 15,705 | 重型表格（分组/透视/集合过滤等企业功能） | HTML: NOASSERTION/archived=false；raw LICENSE.txt 头部 MIT（社区）；企业模块另售；ADR-0004 已否决 | **D** |
| 16 | TanStack Table | https://github.com/TanStack/table | TypeScript, headless 表格原语 | MIT | 2026-08-25 (main) | 28,673 | 表头排序/过滤/列可见性的 headless 原语 | HTML: stars/MIT/archived=false | **B** |
| 17 | react-grid-layout | https://github.com/react-grid-layout/react-grid-layout | React, 可拖拽网格布局 | MIT | 2026-11-01 (master) | 22,501 | 工作区拖拽/缩放/布局持久化 | HTML: stars/MIT；raw LICENSE 核对 MIT | **A** |
| 18 | shadcn/ui | https://github.com/shadcn-ui/ui | TS + Tailwind + Radix 原语 | MIT（**copy-in 模式**，非 npm 运行时依赖） | 2026-11-06 (main) | 129,696 | 对话框/抽屉/tooltip/表单等组件源码拷入本仓 | HTML: stars/MIT/archived=false；组件由 CLI 复制进源码树，可本地改 | **B** |
| 19 | dnd-kit | https://github.com/clauderic/dnd-kit | TypeScript, 拖拽原语 | MIT | 2026-09-24 (main) | 17,892 | 列表排序/拖拽原语（工作区网格已由 rgl 覆盖） | HTML: stars/MIT/archived=false | **C** |
| 20 | OpenTerminal | https://github.com/ErTasselli/OpenTerminal | Next.js 15 / React 19 / TS / Express / SQLite | MIT | pushed 2026-10-06；main 首屏 2026-07-28 | 2,510 | 部件化工作区、命令面板、多源回退链、hover 图例 | Core/HTML: MIT/archived=false；web/package.json 依赖清单；根目录有 docker-compose.yml，未见独立 Dockerfile | **B** |
| 21 | TraderMade Terminal | https://github.com/tradermade/fullstack-market-data-terminal-react | React 19 / Vite 7 / Highcharts Stock 12 / Express 5 / ws | MIT（**仓库 MIT；Highcharts 本体生产需商业授权**） | 2026-05-27 (main) | 0 | WS tick 成形 K 线 + 收盘后 REST 校正、观察列表涨跌榜 | HTML: stars=0/MIT/archived=false；README 明示 Highcharts 商用授权；目录含 Dockerfile/compose/.env.example | **C** |
| 22 | VisualHFT | https://github.com/visualHFT/VisualHFT | .NET 10 / C#（前端另仓） | Apache-2.0 | 2026-10-04 (master) | 1,228 | HFT 可观测终端的面板密度与监控思路 | HTML: Apache-2.0/archived=false；README 徽章 .NET 10 SDK | **C** |
| 23 | tradoor | https://github.com/tradoor-terminal/tradoor | 浏览器加密交易终端（栈未深核） | **AGPL-3.0** | 2026-10-24 (main) | 441 | —（协议排除） | Core Search: AGPL-3.0/archived=false | **D** |
| 24 | pandas-ta-classic（fork） | https://github.com/xgboosted/pandas-ta-classic | Python/pandas 指标 | MIT | 2026-11-27 | 494 | 原 pandas-ta 不可达后的社区分叉，仅作线索 | Search API: MIT/archived=false；未深核代码质量 | **D**（备查） |

---

## 3. 逐候选审计结论

### 3.1 pandas — A（直接采用，冻结依赖）
- **真实性**: 真实，Python 生态核心库。Core API 返回 50,705★、forks 20,756、pushed 2026-12-02、BSD-3-Clause、archived=false、语言 Python、open issues 1,818。
- **代码结构观察**: 单体大仓，`pandas/` 包内部分组 core/seriesframe/io/tseries 等；本项目只把它作为量化层 DataFrame 容器与时间序列工具，不修改其源码。
- **依赖与测试**: 自带 pytest 测试体系；本项目通过 `backend/tests/quant` 固定样本间接约束行为。
- **Docker 支持**: 库本身无 Docker；镜像内 pip 安装即可。
- **已知严重 issue**: open issues 1,818（大库常态）；2.x 存在若干 API 弃用迁移，冻结版本 2.2.3 已锁定。
- **许可证含义**: BSD-3-Clause，允许商用/修改/再分发，须保留版权与免责声明；无传染性。
- **衔接判断**: 与 ADR-0005 纯函数量化层（DataFrame in → DataFrame/dict out）完全契合。

### 3.2 NumPy — A（直接采用，冻结依赖）
- **真实性**: 真实。HTML 内嵌 33,590★；commits/main 首屏 2026-11-27；archived=false。
- **License**: GitHub 检测 NOASSERTION，raw `LICENSE.txt` 头部为 BSD 再分发条款（Copyright 2005–2026 NumPy Developers），判定 **BSD-3-Clause**。
- **用途**: 向量化运算、NaN/inf 处理、统计基元；pandas 底层依赖。
- **风险**: 2.x ABI 变更曾影响部分下游；冻结 numpy 2.2.1 与 pandas 2.2.3 配对，升级时一起验。
- **许可证含义**: BSD-3-Clause，宽松复用。

### 3.3 SciPy — A（直接采用，冻结依赖）
- **真实性**: 真实。15,275★，BSD-3-Clause，2026-11-27 main 提交，archived=false；raw LICENSE.txt 核对 BSD 条款。
- **用途**: V1.0 相关性模块的 Spearman 秩相关、统计分布备选；不引入其建模/优化重型子包。
- **风险**: 体积较大；镜像按需安装 scipy 核心子模块。冻结 scipy 1.15.0。
- **许可证含义**: BSD-3-Clause，宽松复用。

### 3.4 Polars — D（不引入）
- **真实性**: 真实且活跃。40,635★，MIT，2026-11-30 main 提交，archived=false，语言 Rust。
- **不引入理由**:
  1. V1.0 数据规模为多币种多周期日线/小时线 + 宏观/COT 序列，pandas 单进程完全够用，并行查询收益不成立；
  2. 引入第二套 DataFrame API 会割裂量化层一致性，增加测试与维护面；
  3. Rust 工具链进入镜像会抬高 2 核环境的构建成本。
- **替代**: 维持 pandas；若未来千万行级行情落库分析成为需求，再单独立项评估。
- **许可证含义**: MIT，本身无复用障碍，排除纯属工程必要性判断。

### 3.5 TA-Lib（Python 绑定 + C 核心） — D（V1.0 不引入）
- **真实性**: 真实。ta-lib-python 12,452★、BSD-2-Clause、2026-10-15 master；ta-lib C 1,754★、BSD-3-Clause、2026-11-28 main；均 archived=false。
- **构建要求（核查 README 原文）**: ≥0.6.5 起 PyPI wheel 已内含 TA-Lib C 库，无需编译器与独立 C 安装；≥0.8.3 起 C 库静态链接。但非主流平台（musl/Alpine、特定架构）仍可能需源码编译。
- **不引入理由**:
  1. ADR-0005 已冻结指标清单（EMA/SMA/RSI Wilder/MACD/ATR Wilder/BOLL），用 pandas/numpy 自研并配固定样本单测，口径可控、无外部约定歧义；
  2. TA-Lib 的周期/Wilder 平滑约定与自研实现需逐项对账，引入反而增加双口径风险；
  3. 2 核环境下额外 C 依赖的镜像构建与排障成本不划算。
- **重启条件**: 指标广度显著扩大（如 Stoch/ADX/OBV/Ichimoku 等成套引入）时，再评估 TA-Lib wheel 与口径对账。
- **许可证含义**: BSD-2/BSD-3，宽松；排除非协议原因。

### 3.6 vectorbt — D（不引入）
- **真实性**: 真实。10,001★，2026-10-28 master 提交，archived=false。
- **License（raw LICENSE.md 核对）**: **Apache-2.0 + Commons Clause v1.0**。Commons Clause 明确：不得“出售”该软件衍生的产品/服务（含以其功能为实质价值的托管/咨询）。GitHub 检测为 NOASSERTION。
- **不引入理由**:
  1. V1.0 非目标包含策略回测/参数寻优（ARCHITECTURE §8），向量化回测引擎无使用场景；
  2. Commons Clause 对本项目未来若商业化分发构成灰色约束，不值得为非目标功能承担；
  3. 重型依赖，与纯函数量化层定位不符。
- **许可证含义**: Apache 条款 + 销售限制叠加；即便内部使用可辩，V1.0 无场景，直接排除。

### 3.7 pandas-ta — D（原仓库不可达，UNVERIFIED）
- **真实性核查**: `github.com/twopirllc/pandas-ta` 返回 HTTP 404（页面 “Page not found”）；main/master 的 README raw 均 404。原仓库已删除/改名/账户异常，stars、最近提交、License 全部 **UNVERIFIED**，不做估算。
- **旁证**: Search 仅见第三方 fork `xgboosted/pandas-ta-classic`（494★，MIT，2026-11-27），代码质量与维护连续性未深核。
- **不引入理由**: 上游不可达 = 安全补丁与 issue 响应无保障；指标已按 ADR-0005 自研。
- **处置**: 列入未能验证清单；如未来需要指标库，优先评估活跃 fork 或 TA-Lib wheel，不直接依赖 404 上游。

### 3.8 statsmodels — D（V1.0 不引入）
- **真实性**: 真实。11,778★，BSD-3-Clause，2026-11-29 main 提交，archived=false；raw LICENSE.txt 核对。
- **不引入理由**: V1.0 强弱估计为带约束 WLS（ADR-0005 §1），相关为 Pearson/Spearman，均不需要 GLM/状态空间/ARIMA 等建模栈；引入会显著增大后端依赖体积与镜像构建时间。
- **重启条件**: 若 V2 引入宏观时序建模/显著性检验，再评估。
- **许可证含义**: BSD-3-Clause，宽松。

### 3.9 backtesting.py — D（AGPL + 非目标，双重排除）
- **真实性**: 真实。9,333★，forks 1,598，open issues 116，archived=false；Core API license **AGPL-3.0**；pushed 2026-08-05，master 首屏提交 2026-04-28（12 个月内有活动）。
- **不引入理由**:
  1. **协议风险**: AGPL-3.0 具强传染性——网络交互即触发源码披露义务；本终端为可分发的单机/LAN 应用，不得嵌入 AGPL 代码；
  2. **非目标**: V1.0 明确不做策略回测平台（ARCHITECTURE §8）。
- **许可证含义**: AGPL 代码不得直接嵌入分发；仅可作为独立进程隔离调用，V1.0 不做此集成。

### 3.10 方向 B 小结
- 采用：pandas、numpy、scipy（均已在冻结 requirements.txt）。
- 不引入：polars（规模不需要）、TA-Lib（口径与构建成本）、vectorbt（非目标 + Commons Clause）、pandas-ta（上游 404）、statsmodels（建模非目标）、backtesting.py（AGPL + 非目标）。

### 3.11 Lightweight Charts — A（直接采用，附署名义务）
- **真实性**: 真实。18,053★，Apache-2.0，2026-11-11 master 提交，archived=false。
- **用途**: 全部 K 线/柱/面积/成交量与指标叠加；canvas 渲染，适合大数组；hover 图例展示 OHLC 与指标值。
- **License 义务（README LICENSE 段原文要点）**:
  - 基于 Apache-2.0；
  - **“This license requires specifying TradingView as the product creator.”** 必须在用户可见的网页/应用页面加入 NOTICE 文件中的署名声明，并链接 `https://www.tradingview.com/`;
  - 可通过图表配置项 `attributionLogo` 在图表上展示官方链接以满足该要求；
  - 软件内含微软 tslib 部分代码（BSD Zero Clause）。
- **落地动作**: 前端 About/关于页或图表角落保留 TradingView 署名与链接；构建时保留 LICENSE/NOTICE。
- **风险**: 5.x API 较 4.x 有迁移；冻结大版本后锁定 minor，升级走专项验收。

### 3.12 Apache ECharts — A（直接采用，观察发布节奏）
- **真实性**: 真实。67,851★，Apache-2.0，archived=false，默认分支 master。
- **活动观察**: tags/releases 页最新日期 2026-05-12/13，master 首屏提交 2026-05-13；截至审计日约 6.5 个月未见新 tag。仓库未归档，不能据此判定停维，但发布节奏需在 V1.0 维护期持续观察。
- **用途**: 相关性矩阵热力图、八币强弱条形/雷达、波动率仪表盘、宏观柱状；承担 Lightweight Charts 不擅长的热力图与多图联动（ADR-0004 双图表库分工）。
- **风险**: 包体积较大；路由级懒加载；主题色走 DESIGN_TOKENS，避免 indigo/purple 重色。
- **许可证含义**: Apache-2.0，宽松，保留 LICENSE/NOTICE 即可。

### 3.13 Plotly.js — D（已否决）
- **真实性**: 真实。18,395★，MIT，2026-10-20 main 提交，archived=false。
- **不采用理由**: ADR-0004 已记录：同等热力图产出下重于 ECharts；声明式交互层与本项目 Tailwind + 自绘状态徽章体系叠加会增加样式成本。MIT 本身无协议障碍，排除为选型判断。

### 3.14 Recharts — D（不进入冻结栈）
- **真实性**: 真实。27,853★，MIT，2026-11-27 main 提交，archived=false。
- **不采用理由**: React SVG 图表库，适合简单折线/柱状；本项目图表职责已分配给 lightweight-charts（价格序列）与 ECharts（热力/统计），不再引入第三套图表渲染栈。

### 3.15 AG Grid — D（协议边界 + 已否决）
- **真实性**: 真实。15,705★，默认分支 latest，2026-11-30 提交，archived=false。
- **License 拆解（GitHub NOASSERTION）**: 仓库混合发行——`ag-grid-community` 为 MIT；企业模块（行分组、透视、聚合、集合过滤、主从表、范围选择/剪贴板导出、状态栏等）属 **商业授权**。raw LICENSE.txt 头部为 MIT（社区部分）。
- **不采用理由**: ADR-0004 已以“企业功能授权边界 + 包体积”否决；V1.0 观察列表/相关表为排序 + 固定列 + 状态徽章，headless 原语或原生表格即可满足。
- **风险提示**: 若未来误用 `ag-grid-enterprise` 包而无商业授权，构成侵权；依赖清单中不得出现该包。

### 3.16 TanStack Table — B（headless 原语，按需引入）
- **真实性**: 真实。28,673★，MIT，2026-08-25 main 提交，archived=false。
- **可复用点**: 表头排序、过滤、列显隐、分页逻辑的 headless 原语；无样式绑定，可完全套用本项目 Tailwind 设计令牌。
- **定位**: 冻结栈明确的是 TanStack Query（服务端状态）；TanStack Table 非强制，作为表格层候选在 A5 实现时按页面复杂度决定是否引入。
- **许可证含义**: MIT，宽松。

### 3.17 react-grid-layout — A（直接采用，冻结依赖）
- **真实性**: 真实。22,501★，MIT，2026-11-01 master 提交；raw LICENSE 核对 MIT。
- **用途**: 可拖拽工作区：部件增删、拖拽、缩放、布局本地持久化与重载恢复（ADR-0004）。
- **风险**: 1.x 长期稳定；React 18 兼容；布局序列化存入 `workspace_layouts` 表，注意旧布局版本迁移。
- **许可证含义**: MIT，宽松。

### 3.18 shadcn/ui — B（copy-in 组件，非运行时依赖）
- **真实性**: 真实。129,696★，MIT，2026-11-06 main 提交，archived=false。
- **模式说明**: shadcn/ui 不是传统 npm 依赖：CLI 把组件源码（基于 Radix UI 原语 + Tailwind）**复制进本仓源码树**，后续在本地修改。因此：
  - 供应链上不存在“升级 shadcn 包”的运行时依赖，升级是手动比对源码；
  - 许可证随拷贝源码保留 MIT 声明；
  - 引入哪些组件由 A5 按页面需要裁剪，避免整站照搬其默认主题。
- **可复用点**: Dialog/Drawer/Tooltip/Popover/Select/Form 等无样式原语封装。

### 3.19 dnd-kit — C（仅作拖拽原语参考）
- **真实性**: 真实。17,892★，MIT，2026-09-24 main 提交，archived=false。
- **定位**: 列表排序、指针拖拽的底层原语。V1.0 工作区网格拖拽已由 react-grid-layout 覆盖；观察列表排序等细粒度拖拽如确有需要再评估，V1.0 不预置。

### 3.20 OpenTerminal（ErTasselli/OpenTerminal） — B
- **真实性**: 真实。2,510★，forks 427，MIT，archived=false；Core API pushed 2026-10-06，main 首屏提交 2026-07-28；open issues 23。
- **代码结构观察**: 目录 `web/`（前端）、`server/`（Express）、`data/`、`docs/screenshots/`、`.github/workflows/`（有 CI）；根目录存在 `docker-compose.yml`，未见独立 Dockerfile。
- **前端依赖（web/package.json 原文）**: Next.js 15.5、React 19、@tanstack/react-query 5.64、zustand 5.0.3、lightweight-charts 5.0、react-grid-layout 1.5、recharts 2.15、d3 7.9、Tailwind 4、TypeScript 5.7。
- **域与差异**: 面向美股/ETF/加密 + 新闻/期权链/组合跟踪，非外汇跨资产；栈为 Next.js + Express，与本项目 Vite + FastAPI 不兼容，**不可整体集成**。
- **可借鉴点（B）**:
  1. 部件化工作区的增删/拖拽/本地持久化交互；
  2. ⌘K 命令面板式符号检索跳转；
  3. 多数据源自动回退链（单 provider 故障不拖垮整页）——与本项目故障隔离设计同向；
  4. 图表 hover 图例同时展示 OHLC 与各激活指标值的信息层级。
- **许可证含义**: MIT，借鉴代码片段须保留版权声明；设计思路不受限制。

### 3.21 TraderMade Terminal（tradermade/fullstack-market-data-terminal-react） — C
- **真实性**: 真实官方样例仓。0★，MIT，2026-05-27 main 提交，archived=false；目录含 Dockerfile、docker-compose.yml、.dockerignore、.env.example、server.js、src/、data/。
- **技术栈（README 原文）**: React 19、Vite 7、Highcharts/Highcharts Stock 12、highcharts-react-official、Tailwind 4、Express 5、ws；数据走 TraderMade REST + WebSocket。
- **关键约束（README 明示）**: Highcharts Stock 核心依赖；个人/非商业测试免费，**生产企业商用需购买 Highcharts 商业授权**。
- **不采用理由**: 图表层与冻结的 lightweight-charts/ECharts 冲突；后端 Express 与 FastAPI 冲突；React 19 与冻结 React 18 不一致；0 star 样例仓，代码可维护性证据弱。
- **可借鉴点（C）**: WS tick 驱动成形 K 线、收盘后 REST 校正为已收盘 K 线的数据流；观察列表涨跌榜与全局货币/金属/能源/指数分页组织；深色/浅色主题与品牌配置走 `.env`。

### 3.22 VisualHFT — C
- **真实性**: 真实。1,228★，Apache-2.0，2026-10-04 master 提交，archived=false。
- **栈差异**: README 徽章与环境要求为 .NET 10 SDK / C#，前端另仓；与本项目 Python + React 栈不兼容。
- **可借鉴点（C）**: HFT 可观测终端的高密度面板布局、实时监控告警信息层级；不引入代码。

### 3.23 tradoor — D（AGPL 排除）
- **真实性**: 真实。441★，**AGPL-3.0**，2026-10-24 main 提交，archived=false。
- **排除理由**: AGPL 传染性 + 网络交互披露义务，不得嵌入本可分发终端；域为加密货币现货终端，与 V1.0 跨资产分析定位不同。

### 3.24 方向 A 其余候选名核查记录
- **Freox**: Search 仅命中 `Spoofkapoof/freox`（3★，MIT，2026-07-10，自述 BETA/WIP 实时外汇驾驶舱，含强弱表）；其 main 分支 README 404，默认分支未确认。**未发现同名成熟终端仓库**，判定 D/证据不足。
- **Gold Dashboard**: 命中均为 0–6★ 的 Streamlit/课程项目（如 `ping351522-code/gold-dashboard` 1★、`Econ-G/Gold-Dashboard` 1★ MIT、`mrohailtrader/GoldDashboard` 0★、`armza332/alpha-traders` 6★）；**无 canonical 仓库**，D。
- **CurrencyPulse**: 命中 0–1★ 全栈课程项目（`SarthakG1801/...` 1★、`anubrotoGhose/CurrencyPulse` 0★ 等），多数无 License；**无 canonical 仓库**，D。
- **Macro Dashboard**: 命中 0–14★ 个人宏观看板（`aleksey-karasev/Ultimate-Macroeconomics-Dashboard` 14★ MIT 等）；**无 canonical 成熟仓库**，D。
- **通用方向补充**: 开源交易终端方向另见 `suenot/profitmaker`（369★，NOASSERTION）、`OpenTradeOSS/OpenTrade`（260★，NOASSERTION）、`SoCloseSociety/TradeBobbyTerminal`（27★，NOASSERTION）、`triphopp/bloomberg-terminal`（6★，无 License）；许可证未澄清前一律不采用。

---

## 4. 分级覆盖核对
- **A（直接集成）**: pandas、NumPy、SciPy、Lightweight Charts、Apache ECharts、react-grid-layout。
- **B（复用部分组件/设计/原语）**: TanStack Table、shadcn/ui、OpenTerminal。
- **C（只借鉴架构思路）**: dnd-kit、TraderMade Terminal、VisualHFT。
- **D（不采用）**: Polars、TA-Lib（Py/C）、vectorbt、pandas-ta、statsmodels、backtesting.py、Plotly.js、Recharts、AG Grid、tradoor、Freox/Gold Dashboard/CurrencyPulse/Macro Dashboard 各小仓、profitmaker/OpenTrade/TradeBobby/bloomberg-terminal（许可证未澄清）。

## 5. 许可证风险速览（详见 REUSE_PLAN §4）
- **宽松可用**: MIT、BSD-2-Clause、BSD-3-Clause、Apache-2.0（须保留 LICENSE/NOTICE）。
- **传染性，禁止嵌入分发**: AGPL-3.0（backtesting.py、tradoor）。
- **附加限制**: Apache-2.0 + Commons Clause（vectorbt，禁止转售衍生产品）；混合协议（AG Grid：社区 MIT / 企业商业）。
- **署名义务**: Lightweight Charts（Apache-2.0 附加 TradingView 署名 + 链接要求）。
- **未澄清**: NOASSERTION / 无 LICENSE 仓库，一律不引入。

## 6. 未能验证清单（UNVERIFIED，禁止凑数）
1. **twopirllc/pandas-ta**: 仓库 404，stars/pushed_at/license 全部不可达；仅记录第三方 fork `xgboosted/pandas-ta-classic` 的 Search 快照（494★ MIT 2026-11-27），未克隆审计。
2. **Freox 成熟终端**: 无对应知名仓库；唯一同名 WIP 仓 README 缺失，代码完成度未核实。
3. **Gold Dashboard / CurrencyPulse / Macro Dashboard**: 无 canonical 仓库；命中小仓的代码质量、测试、Docker 支持未逐一深核。
4. **numpy GitHub 许可证检测**: 页面报 NOASSERTION，已用 raw LICENSE.txt 判定 BSD-3-Clause；若官方后续更换协议需复核。
5. **echarts 2026-05 后提交节奏**: 提交页首屏与 tags 均停在 2026-05-13，未排除页面渲染取到旧视图；仓库未归档，真实提交频率需后续以 API 或克隆复核。
6. **vectorbt / ag-grid 许可证**: GitHub NOASSERTION；已分别按 raw LICENSE.md 与仓库结构拆解，企业/附加条款边界以官方合同文本为准。
7. **profitmaker / OpenTrade / TradeBobbyTerminal**: License NOASSERTION，未读取其 LICENSE 原文；结论为“暂不采用”，非“协议违规”。
8. **测试覆盖 / issue 倾向**: 除有 CI 目录或徽章者外，未克隆跑测；各仓库 open issues 深度、破坏性变更历史未做逐条审计。
