# QA 审计报告 — FX Intelligence Terminal V1.0（A8 独立审计）

> 审计人：A8 QA / 审计工程师。以下结论均来自重新跑测试套件并通过 HTTP 驱动真实运行
> 实例；未采信开发者的完成声明。脚本：`tests/qa/api_audit.py`、
> `tests/qa/algo_check.py`；原始输出：`tests/qa/raw/`。

## 0. 环境

| 项目 | 取值 |
|---|---|
| 主机 | Linux 2 vCPU / 4 GB，Python 3.12.11，Node 22.23.4 |
| 后端虚拟环境 | `backend/.venv`（pytest 8.3.4，pytest-asyncio 0.25.0，FastAPI 0.115.6） |
| QA 使用的数据库 | SQLite，独立文件：`tests/qa/raw/fx_demo.db`（demo，端口 8030）、`fx_live.db`（live，端口 8031）；未触碰 :8000 上的开发库 |
| 可用密钥 | 无（`TWELVE_DATA_API_KEY`、`FRED_API_KEY` 均缺失） |
| 外部可达性 | Frankfurter（`api.frankfurter.dev`）可达；CFTC 批量 CSV 返回 403 / 不稳定；无 Docker 守护进程 |
| 审计权限 | 对 `backend/**`、`frontend/**`、`deployment/**` 只读；仅写入 `docs/QA_REPORT.md`、`docs/BUG_TRACKER.md`、`docs/ACCEPTANCE_REPORT.md`、`tests/qa/**` |

## A. 自动化测试复跑

### A.1 后端 — `cd backend && .venv/bin/python -m pytest -rs`

```
collected 102 items
...
================= 102 passed, 1 warning in 26.00s =================
```

- **通过 102，失败 0，跳过 0。** 唯一的 warning 是 Starlette testclient 带来的第三方
  `anyio.abc.BlockingPortal` 弃用告警；没有任何测试结果依赖它。
- 用例构成（收集数）：`api/` 52，`integration/` 3，`quant/` 34
  （correlation 9、indicators 9、strength 10、volatility 6），`unit/` 13
  （demo 8、frankfurter 5）。
- **跳过调用方式附注（BUG-013）：** 从仓库根目录直接运行 pytest，未 `cd backend`
  （也未用 `-c backend/pytest.ini`）时，`pytest.ini` 不会被加载；asyncio 退回 strict
  模式，52 个 API 异步用例被跳过：

  ```
  ================= 50 passed, 52 skipped, 53 warnings in 16.65s =================
  SKIPPED [52] ... async def function and no async plugin installed
  ```

  文档/Makefile 规定的调用方式（`cd backend && pytest`）会加载配置并跑完全部 102 个
  用例且全绿。证据：`tests/qa/raw_backend_pytest.txt`、
  `tests/qa/raw_backend_pytest_rootdir.txt`。

### A.2 前端 — `cd frontend && npx vitest run`

```
 ✓ src/tests/client.spec.ts (3 tests)
 ✓ src/tests/AsyncBoundary.spec.tsx (5 tests)
 ✓ src/tests/QuoteTable.spec.tsx (2 tests)
 ✓ src/tests/format.spec.ts (4 tests)
 ✓ src/tests/theme.spec.ts (2 tests)
 ✓ src/tests/capabilities.spec.ts (2 tests)
 ✓ src/tests/StatusBadge.spec.tsx (8 tests)
 Test Files  7 passed (7)
      Tests  26 passed (26)
```

- **通过 26，失败 0，跳过 0。** 证据：`tests/qa/raw_frontend_vitest.txt`。

### A.3 前端构建 — `cd frontend && npm run build`

```
dist/index.html                            0.43 kB │ gzip:   0.29 kB
...
✓ built in 23.77s
```

- 构建成功，产出 `dist/index.html` 及带哈希的静态资源。单独执行
  `npx tsc --noEmit` 退出码为 0（无类型错误）。注意：`package.json` 的 `build`
  脚本只有 `vite build`；README 将其描述为 "tsc + vite build"，但显式运行类型检查可通过。
  证据：`tests/qa/raw_frontend_build.txt`。

## B. 运行时黑盒测试

启动了两个实例，使用独立 SQLite 文件与端口，避免污染 :8000 上的开发数据库。独立检查器
`tests/qa/api_audit.py --base <url> --mode <demo|live>` 可复现以下每一项检查；
demo 运行 **25/25 PASS**，live 运行 **28/28 PASS**
（`tests/qa/raw/api_audit_demo.txt`、`tests/qa/raw/api_audit_live.txt`）。

### B.1 健康检查

demo `GET /api/v1/health`：

```json
{"data":{"status":"ok","version":"1.0.0","mode":"demo","time_utc":"2026-12-02T03:57:37Z",
"database":"ok","providers":[{"name":"demo","healthy":true},{"name":"fred","healthy":false},
{"name":"cftc","healthy":false}]},"meta":{"status":"LIVE","provider":"system",...}}
```

- `status=ok`、`mode=demo`、`database=ok`；控制面 `meta.status=LIVE`、
  `provider=system`，符合 API_SPEC §1。live 实例上报 `mode=live`，providers 为
  `frankfurter, dxy, gold, fred, cftc`。

### B.2 品种清单与能力矩阵

- demo 清单：36 行 = **28 个规格内 FX 对** + DXY + XAUUSD + 6 个 reserved
  （US10Y/US02Y/SPX/NASDAQ/WTI/BTCUSD）。28 个规格内 FX 集合完全匹配
  （`missing_fx=[]`）。
- `meta.capabilities` 存在，共 30 条（28 + DXY + XAUUSD）；reserved 品种不进入该矩阵。
- live：DXY 能力 `{timeframes: [], native: [], aggregated: [], provider: null,
  status: UNAVAILABLE}`；EURUSD `{timeframes: [1D,1W], native: [1D],
  aggregated: [1W], provider: frankfurter, status: REFERENCE}`。
- 附注：reserved 品种仍出现在品种清单本身中（BUG-007）。

### B.3 蜡烛、provenance、时间戳

demo `GET /market/candles?symbol=EURUSD&timeframe=1D&limit=30`：

- Provenance 包含全部 13 个规格字段（`symbol, provider, timeframe,
  price_type, status, is_simulated, is_aggregated, aggregated_from,
  source_timestamp, received_timestamp, ohlc_construction, license, note`）；
  `provenance_missing=[]`。
- 1D K 线对齐到 `00:00:00Z`（`non_midnight=0`）；**无未来蜡烛**
  （`future=0`，末根 `2026-12-02T00:00:00Z` ≤ 当前 UTC）；全部 `v=null`。
- demo 的 1W K 线按周一对齐；volume 为 null。
- live 1D：`status=REFERENCE`、`provider=frankfurter`、
  `ohlc_construction=flat`，volume `{None}`；真实 ECB 汇率例如
  `2026-11-25 o=h=l=c=1.0935`。live 1W：`is_aggregated=true,
  aggregated_from=1D, status=REFERENCE`。
- **观察到的缺陷：** live 蜡烛时间戳为仅日期的 `YYYY-MM-DD`，而非 ISO UTC
  （BUG-002）；未完成的当前周被纳入 live 1W，且周标签在 demo 与 live 之间不一致
  （BUG-003）。

### B.4 货币强弱

- demo/live 均恰好返回 **8 种货币**
  `AUD, CAD, CHF, EUR, GBP, JPY, NZD, USD`；`|constraint_sum|=0.00e+00`
  （< 1e-9）；每一行都带 `rank, confidence, sample_size, quality`。
- live 强弱为 `meta.status=REFERENCE`。

### B.5 相关性

- Pearson 与 Spearman 均返回方阵，矩阵对称
  （`|m[i][j]-m[j][i]| < 1e-9`），对角线 = 1.0，并回显请求的
  `method`；`sample_size=100`。
- 非法 method `kendall` → **HTTP 400** `{"error":{"code":"VALIDATION_ERROR",
  "message":"method must be pearson or spearman",...}}`。
- 缺口：响应缺少规格字段 `timeframe`（BUG-006）。

### B.6 波动率与指标

- `/volatility` 返回 28 行，字段含 `atr, atr_pct, hv_annualized,
  hv_percentile, rank, change, window, sample_size, status, provider`。
- `/indicators?indicators=ema20,rsi,macd,atr,bb` 返回序列
  `ema20, rsi14, macd{macd,signal,hist}, atr14, bb20{middle,upper,lower}`。
- 未知指标 `bogus` → HTTP 400 `VALIDATION_ERROR`，`detail` 中给出合法指标键列表。

### B.7 宏观与 COT

- `/macro/series`：**12 行**（≥10），每行 `status=UNAVAILABLE`、
  `requires_api_key=true`、`last_observation_date=null`，备注
  `FRED_API_KEY not configured`。
- `/macro/observations?series_id=CPIAUCSL`：HTTP 200，`observations=[]`，
  `meta.status=UNAVAILABLE` —— 无编造的观测值。
- `/cot`：`status=UNAVAILABLE`、`items=[]` —— 无编造的持仓数据。
- 序列行多出规格外字段 `category`（BUG-014）。

### B.8 自选列表 CRUD

- 种子默认列表：EURUSD、GBPUSD、USDJPY、EURJPY、GBPJPY、XAUUSD。
- 重复 POST EURUSD → **HTTP 409** `CONFLICT`。
- 未知品种 `XYZUSD` → **HTTP 400** `INVALID_SYMBOL`。
- DELETE 返回 `{"data":{"deleted":true}}`；对未知工作区 PUT → 404
  `NOT_FOUND`。
- 排序端点未严格按请求顺序排列（BUG-010）。

### B.9 工作区与重启持久化

- `GET /workspaces` 种子写入 `ws_default_terminal`（默认）与
  `ws_default_modern`。POST 一个 QA 工作区 → HTTP 201，id `ws_efeeca`。
- PUT 改名 → 200，`updated_at` 推进。
- **重启测试：** 停止 uvicorn，用同一 SQLite 文件重启。新建/改名的
  `ws_efeeca`（"QA WS Renamed"）连同改名后的名称与此前的 `updated_at` 都保留下来
  —— 新建/更新**确实**跨重启持久化。
- **缺陷：** 被删除的 `ws_default_modern` 在重启时被种子重新插入
  （`created_at` = 重启时刻）；自选默认品种同样会被补回。删除不持久
  （BUG-001，P2）。

### B.10 静态 SPA 与深链接

`GET /`、`/charts`、`/strength`、`/correlation`、`/volatility`、`/macro`、
`/watchlist`、`/workspace`、`/system` 均返回 **HTTP 200** `text/html`；
`/charts` 与 `/` 返回字节完全相同的 `index.html`（md5 一致），HTML 中引用
`/assets/…`。客户端路由的 SPA 回退正常工作。既有截图
（`docs/screenshots/dashboard.png`）可见红色 "SIMULATED DATA" 横幅、逐组件的
SIMULATED/UNAVAILABLE 徽标，以及 demo 的 DXY/XAUUSD 面板。

### B.11 错误包

未知品种 `NOPE` → HTTP 400：

```json
{"error":{"code":"INVALID_SYMBOL","message":"unknown symbol NOPE","detail":{"symbol":"NOPE"}}}
```

错误包 `{error:{code,message,detail}}` 符合 API_SPEC §1。

### B.12 Live 模式隔离

- `/market/candles?symbol=EURUSD&timeframe=1h` → **HTTP 400**
  `UNSUPPORTED_TIMEFRAME`，`detail.supported=["1D","1W"]` —— 未伪造任何分钟级
  插值数据。
- `/market/quote?symbol=DXY` → HTTP 200 `status=UNAVAILABLE`，
  `price=null, mid=null, is_simulated=false`；XAUUSD 相同。
- `/market/quotes?symbols=EURUSD,DXY,XAUUSD` 只返回 EURUSD；DXY/XAUUSD 被省略并
  列入 `meta.warnings`。
- `/providers/status` 名称：`frankfurter, dxy, gold, fred, cftc` —— live 中
  **没有 demo provider**。
- live 1D = REFERENCE / flat / volume null（见 B.3）。

## C. 算法独立核对

`tests/qa/algo_check.py` 用纯 Python 从原始 OHLC 重算 **RSI(14, Wilder)** 与
**ATR(14, Wilder)**；不 import `app.quant`。它按时间戳对齐 API 序列与独立序列，
比较重叠尾部（demo 30 根 / live 20 根），容差 `1e-6`。

demo（`fx_demo.db`，8030）：

```
[RSI14] compared 30 overlapping bars | max|Δ|=0.000e+00 | mean|Δ|=0.000e+00 | last 2026-12-02: api=51.437892 calc=51.437892
[ATR14] compared 30 overlapping bars | max|Δ|=0.000e+00 | mean|Δ|=0.000e+00 | last 2026-12-02: api=0.004244 calc=0.004244
RESULT: PASS
```

live（`fx_live.db`，8031，真实 Frankfurter 收盘价）：

```
[RSI14] compared 20 overlapping bars | max|Δ|=0.000e+00 | mean|Δ|=0.000e+00 | last 2026-12-01: api=32.382424 calc=32.382424
[ATR14] compared 20 overlapping bars | max|Δ|=0.000e+00 | mean|Δ|=0.000e+00 | last 2026-12-01: api=0.003247 calc=0.003247
RESULT: PASS
```

- 两个指标在两份数据集上的最大绝对误差均为 `0.0`，远低于 `1e-6` 阈值。
  证据：`tests/qa/raw/algo_check_demo.txt`、`tests/qa/raw/algo_check_live.txt`。

## D. 数据诚信与安全审计

### D.1 硬编码密钥 / 入库环境变量

- 在 `backend/app`、`frontend/src`、`scripts`、`deployment`、根配置与 docs 中
  `grep` 检索 `sk-<token>`、`Bearer <token>`、`api_key="<literal>"`：**未发现**。
- `git status --porcelain` 中**没有 `.env`**；树内不存在 `.env` 文件（仅有
  空密钥 / `changeme` 占位的 `.env.example`）。`.gitignore` 覆盖
  `.env`、`.env.local`、`.env.*.local`。
- `frontend/dist` 扫描：无 `sk-…`、无 `Bearer …`、无 `TWELVE_DATA_API_KEY` /
  `FRED_API_KEY` 字面量；唯一的厂商字符串是系统页面上的 `FRED` 标签。前端不持有
  任何凭证，仅把主题存入 `localStorage`。

### D.2 Demo 数据泄漏进 live

- `providers/manager.py:45-57`：live 模式下构造器完全排除 `DemoProvider`；
  `DemoProvider` 仅在 `settings.is_demo` 时实例化。grep 确认 `DemoProvider` 只在
  manager 中被引用。不存在把 demo 序列注入 live 响应的代码路径。
- DXY/Gold provider 为占位实现，返回 `None`/`UNAVAILABLE`；DXY 指数**不会**由一篮子
  汇率推导出来冒充 DXY（`dxy_provider.py`、`gold_provider.py`），符合 ADR-0003 §6。
- 供应商密钥走查询参数（`apikey`、`api_key`）；`enabled` 以密钥非空为门槛。

### D.3 CORS

- `config.py:43` 默认 `CORS_ORIGINS="*"`；`main.py:76-83` 将通配符映射为
  `allow_origins=["*"]`、`allow_credentials=False`，方法/头为 `*`。
- 通配符默认值与 `SECURITY_AUDIT.md §5` 矛盾，后者记载的是显式
  localhost/127 来源（BUG-004）。在无鉴权前提下，用户浏览器打开的任意网页都可跨域
  访问该内网终端。

### D.4 日志

- `core/logging.py` 对匹配 `key|token|secret|password|authorization` 模式的
  message/args 做脱敏。脱敏只作用于 `str` 值；非字符串容器会绕过它
  （BUG-011，当前风险低）。
- 已注册路由中未发现调试/管理/密钥转储类端点。

### D.5 诚信规则抽查

- 无合成成交量：所有受检蜡烛集均上报 `v=null`。
- Frankfurter 载荷为 `REFERENCE`，绝不为 `LIVE`；flat OHLC 标记为
  `ohlc_construction=flat`。
- 缺失数据源降级为 `UNAVAILABLE` 并附说明备注，而不是返回 0 或编造行
  （宏观、COT、DXY、XAUUSD 均已核实）。

## E. 文档与实现一致性

### E.1 表结构抽查（`models.py` 对照 `DATABASE_SCHEMA.md`）

逐列比对三张表：

| 表 | 文档列 | 模型列 | 差异 |
|---|---|---|---|
| `market_candles` | id, symbol, timeframe, provider, ts, open, high, low, close, volume, status, is_simulated, is_aggregated, aggregated_from, source_timestamp, received_timestamp；唯一约束 (symbol,timeframe,provider,ts) | 完全一致 | **无** |
| `workspaces` | id, name, layout_mode, layout_json, is_default, created_at, updated_at | 完全一致 | **无** |
| `macro_observations` | id, series_id（FK CASCADE）, date, value, release_date, is_revised；唯一约束 (series_id,date) | 完全一致 | **无** |

模型定义 17 张表，与 `ARCHITECTURE.md §5` 及 schema 文档的 17 个小节一致。

### E.2 API 契约抽查（`API_SPEC.md` 对照真实响应）

| 端点 | 结果 |
|---|---|
| `/market/candles` | 规格字段齐全；蜡烛行 `{t,o,h,l,c,v}` 匹配。无缺失/多余。 |
| `/currency-strength` | 载荷与货币行字段与规格完全匹配。无缺失/多余。 |
| `/correlation` | **缺少规格字段 `timeframe`**（BUG-006）。无多余字段。 |
| `/macro/series` | 规格字段齐全；多出规格外 `category` 字段（BUG-014）。 |
| `/market/quote` | 16 个规格字段齐全；无多余。 |
| `/providers/status` | 行与 `capabilities` 字段匹配规格（`timeframes, native_timeframes,
aggregated_timeframes, symbols, realtime, volume`）。 |

### E.3 文档清单

- `docs/` 下共 24 个 Markdown 文件（5 个 ADR + 19 个顶层），达到 ≥20 份的目标。
- README §6 引用 `QA_REPORT.md`、`BUG_TRACKER.md`、
  `ACCEPTANCE_REPORT.md`；这三份即随本报告归档的 A8 交付物。
- `README §5` 称后端 "92 tests"；实际为 102（BUG-008）。

### E.4 部署 / Docker

- `docker-compose.yml` 可被 `yaml.safe_load` 解析；服务为 `app`、`db`。
- 各 shell 脚本与 `entrypoint.sh` 通过 `bash -n` 语法检查；
  `frontend/package-lock.json` 存在，供 Dockerfile 的 `npm ci` 阶段使用。
- 本机**未安装** Docker；`PROJECT_STATUS.md §环境限制`、`DEPLOYMENT.md §9`、
  `USER_MANUAL.md` 及 compose 头部均声明容器构建/运行与真实 PostgreSQL 连接
  **未执行**，仅做静态校验。该项诚信要求已满足。
- 未验证的 compose 交互：`app.depends_on` 引用了被 postgres profile 门控的
  `db` 服务（BUG-015）。

## F. 覆盖盲区（本次审计未证明的部分）

1. **未复跑浏览器 E2E。** 本环境未安装 Playwright；`tests/e2e/smoke.mjs` 无法执行。
   9/9 的 `smoke-results.json` 与截图是既有产物，本次未在此独立复现（BUG-012）。
   真实浏览器中的 UI 交互、十字线/图表渲染，以及长连接上的 WS 推送，均未做端到端
   驱动。
2. **未连接 PostgreSQL。** 只走了默认 SQLite 路径；PG 的 SQL/类型行为未验证，
   文档中已如实说明。
3. **未构建/运行 Docker。** 镜像未构建也未启动；compose 接线仅为静态检查。
4. **未测试带密钥的 provider。** Twelve Data / FRED 代码路径未用真实密钥驱动
  （无密钥可用）；其 enabled/UNAVAILABLE 门槛仅读代码确认。
5. **WebSocket 通道**（`/ws/market`、`/ws/dashboard`）只做了代码与单元/集成测试层面
   的查看，本次审计未在持久 WS 连接上驱动。
6. **未做负载/并发**测试；25.75s 冷缓存强弱延迟（BUG-005）是单次请求观测。
7. 未评审移动端/响应式布局与无障碍可达性。

## G. 分节结论

| 分节 | 结论 |
|---|---|
| A 自动化测试 | **PASS** —— 后端 102 全绿，前端 26 全绿，构建 + 类型检查干净。附注：根目录调用 pytest 会静默跳过 52 个异步用例（BUG-013）。 |
| B 运行时黑盒 | **PASS（带缺陷）** —— 错误包、诚信规则、模式隔离与 CRUD 行为均已验证；遗留问题 BUG-001/002/003/010。 |
| C 算法核对 | **PASS** —— RSI14 / ATR14 与独立 Wilder 实现匹配，demo 与 live 最大误差 0.0。 |
| D 诚信与安全 | **PASS（带附注）** —— 入库包/demo 包无密钥，demo 被排除在 live 之外，无编造的 DXY/成交量；遗留问题 BUG-004/011。 |
| E 文档一致性 | **PARTIAL** —— 抽查的 3 张表匹配；6 个端点检查有 1 个缺字段、1 个多字段；文档数量与 Docker 未执行披露达标；遗留问题 BUG-006/008/014/015。 |


## 二次审计修复回归（2026-12-03，云主机）

| 检查 | 命令 | 结果 |
|---|---|---|
| 后端全套 | `backend/.venv/bin/python -m pytest backend/tests` | 112 passed，0 failed，0 skipped |
| 前端单元 | `npm test` | 10 files / 30 tests passed |
| TypeScript | `npm run typecheck` | 退出码 0 |
| 生产构建 | `npm run build` | Vite 构建成功 |
| 浏览器 E2E | `PLAYWRIGHT_BROWSERS_PATH=/home/user/.cache/ms-playwright npm run test:e2e` | 3 passed（strength 黑屏回归、2×2 四图、工作区创建/自动保存/删除） |

新增后端固定样本覆盖：两个不相连分量、孤立货币、部分边、完整输入、28 请求队列、队列超时 stale、完整周过滤、UTC 时间戳、默认数据不复活、部分自选重排、嵌套日志脱敏。
新增前端覆盖：波动率 null、不可识别货币 null、2×2 四图；分析请求超时与 240 秒配额队列对齐（260 秒），部分样本/stale warnings 在页面显示。
测试环境明确清除 TWELVE_DATA_API_KEY/FRED_API_KEY，防止开发者凭证导致测试意外访问付费接口。

**限制**：本次云回归使用 Demo 数据与离线 mock；没有据此声称真实供应商 Key 已验证。Docker/PostgreSQL 仍未执行。

## 修复包复核回归（2026-12-03，云主机 + 本地）

| 检查 | 命令 | 结果 |
|---|---|---|
| 后端全套（云主机） | `backend/.venv/bin/python -m pytest backend/tests -o addopts=""` | 123 passed，0 failed，0 skipped |
| 前端单元 | `npx vitest run` | 11 files / 33 tests passed |
| TypeScript | `npx tsc --noEmit` | 退出码 0 |
| 生产构建 | `npx vite build` | 成功 |
| Chromium E2E | `PLAYWRIGHT_BROWSERS_PATH=/home/user/.cache/ms-playwright npm run test:e2e` | 5 passed |
| 后端全套（本地覆盖后） | `backend\.venv\Scripts\python.exe -m pytest backend\tests -o addopts=""` | 见本地复核记录 |

本轮新增覆盖：
- 限流：8/分钟滑动窗口（虚拟时钟）、超时不消耗槽位、Retry-After 60 秒不提前释放、429 后下一次上游调用确实被推迟。
- 额度：日上限阻塞、重启后计数保留、UTC 跨日重置、额度耗尽时不发上游请求且返回 stale/None。
- 量化：覆盖集合变化时 `change` 全部为 null 且带原因；集合稳定时 change 可比较、和为零；首期无变化原因。
- 前端：波动率/强弱首次挂载只有 1 个 enabled 查询；强弱跨周期卡标题等于实际周期数；旧“跨周期快照”文案不再出现。
- E2E：波动率首次打开只发 1 个 `/api/v1/volatility` 请求；强弱页单周期空态文案正确。

**限制**：云回归仍使用 Demo 数据与离线 mock 上游；未据此声称真实供应商 Key、Docker/PostgreSQL 已验证。
