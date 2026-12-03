# BUG Tracker — FX Intelligence Terminal V1.0 (A8 Independent QA)

> Audited by: A8 QA / audit engineer. Evidence was collected by re-running tests and
> hitting a real running instance; claims are not taken from developer self-report.
> Severity: **P0** 无法运行 / 严重安全; **P1** 核心功能错误; **P2** 重要功能问题;
> **P3** 一般问题; **P4** 建议 / 文档与工具链.
>
> 二次审计后：已修复 12 项，范围外 2 项，Docker 未验证 1 项（共 15 项）。
> This file logs defects only; fixes are assigned by A0 to the owning engineer.

| ID | 严重级 | 模块 | 现象 | 复现步骤 | 证据 | 影响 | 建议 | 状态 |
|---|---|---|---|---|---|---|---|---|
| BUG-001 | P2 | backend/db seed | 被删除的默认工作区（及默认自选品种）在进程重启后被种子数据重新插回，删除不持久。 | 1) 启动 demo 库；2) `DELETE /api/v1/workspaces/ws_default_modern` 返回 200 `deleted:true`；3) 停止 uvicorn，用同一 `DATABASE_URL` 重启；4) `GET /api/v1/workspaces`，该工作区再次出现，`created_at` 为重启时刻。自选列表同理：`seed_watchlist` 会补回缺失的默认品种。 | 重启后 GET 输出含 `ws_default_modern`，`created_at=2026-12-02T03:59:48Z`（重启时刻）；`backend/app/db/seed.py:78-91`（watchlist 补建）、`seed.py:94-106`（workspace 补建）按“记录不存在即补建”。 | 用户删除默认布局/品种的操作重启后被复原；工作区与自选的最终状态与用户最后一次操作不一致。 | seed 不应仅凭“不存在”就补建；改为维护软删除标记 / 版本号，或仅在首次初始化（空库）时写入默认行，后续启动只做缺失字段补齐、不复活已删行。 | Fixed（二次审计收口） |
| BUG-002 | P3 | backend/providers/frankfurter | live 模式 1D 蜡烛时间戳为日期串 `YYYY-MM-DD`，不符合 API_SPEC §1“所有时间戳为 ISO-8601 UTC 字符串”，且与 demo / 指标序列的 `…T00:00:00Z` 格式不一致。 | `GET /api/v1/market/candles?symbol=EURUSD&timeframe=1D`（live 8031）对比 demo（8030）。 | live 首根 `t="2026-11-25"`；demo `t="2026-11-28T00:00:00Z"`；`backend/app/providers/frankfurter.py:140` 直接把上游日期键 `day` 写入 `Candle(t=day)`。 | 契约不一致；做严格 ISO 解析或跨序列按时间戳对齐的下游可能出错。当前前端 `Date.parse` 可兼容日期串，故未造成可见崩溃。 | 统一输出 ISO-8601 UTC（日期补 `T00:00:00Z`），并在契约测试中锁定两种模式的时间格式。 | Fixed（二次审计收口） |
| BUG-003 | P3 | backend/providers/frankfurter（1W 聚合） | 未完成的当前周被纳入 1W 周线；周桶标签 live 取最后交易日（周五），demo 取周一，两种模式口径不一致。ADR-0003 §4 要求桶完全覆盖才可聚合。 | live 请求 1W，末根为当周未结束交易日；对比 demo 1W 时间戳。 | live 1W 末根 `2026-12-01`（当周尚未结束）；`frankfurter.py:146-162` `_aggregate_weekly` 未剔除未完成桶；demo 1W 为周一 `2025-12-22`。 | 不完整周被当作完整周线展示；周标签口径在 demo/live 间不统一。 | 剔除最后未完成的 ISO 周；在 spec 中固定周桶标签（周一或周五其一），两种 provider 一致遵守。 | Fixed（二次审计收口） |
| BUG-004 | P3 | backend/config + docs/SECURITY_AUDIT | CORS 默认值为通配 `*`，但 SECURITY_AUDIT §5 记载默认是 localhost/127.0.0.1 开发源，文档与代码不符。通配时 `allow_credentials=False`。 | 未提供 `.env` 启动，检查 `main.py` 生效的 CORS 中间件；对照安全文档。 | `backend/app/core/config.py:43` `cors_origins` 默认 `"*"`；`main.py:76-83` `allow_origins=["*"]`、`allow_credentials=not allow_all`；`docs/SECURITY_AUDIT.md:105` 写“default: localhost/127.0.0.1 dev origins”。 | V1.0 无鉴权，任意网页可在受害者浏览器中跨域访问 LAN 终端并读取行情/自选/工作区；安全文档低估了默认暴露面。 | 默认改为显式本机/LAN 源；或在安全文档如实记录 wildcard 默认值与对应风险，二选一保持文档-代码一致。 | Fixed（二次审计收口） |
| BUG-005 | P3 | backend/analysis 性能 | live 冷缓存下 `/currency-strength` 顺序扇出 28 个 Frankfurter 请求，实测冷启动 25.75s 才返回；端点长时间阻塞。 | 清空 live 库后冷启动，`curl -m 60 -w '%{time_total}' /api/v1/currency-strength`。 | `time_total=25.752796s`，HTTP 200，8 币种、Σ=0；`provider/manager.py:91-119` 逐品种顺序取数。 | 首屏强度/相关性页面可能超时或长时间无响应；15s 量级的客户端超时会误判为失败。 | 并行抓取、启动预热、缩短单次上游超时，或先返回缓存快照再后台刷新；为分析端点增加可观测耗时指标。 | Fixed（二次审计收口） |
| BUG-006 | P4 | backend/api/correlation | 相关性响应缺少 API_SPEC §3 规定的 `timeframe` 字段。 | `GET /api/v1/correlation?symbols=EURUSD,GBPUSD,USDJPY&window=100&method=pearson` 对照 spec。 | 实际 keys：`symbols, matrix, window, method, sample_size, as_of, note`；spec §3 载荷含 `"timeframe": "1D"`。 | 前端/下游无法从载荷直接确认所用周期，需额外约定。 | 响应补 `timeframe` 字段（当前为 `1D`）。 | Fixed（二次审计收口） |
| BUG-007 | P4 | backend/api/instruments | 6 个 reserved 品种（US10Y/US02Y/SPX/NASDAQ/WTI/BTCUSD）出现在 `/market/instruments`；API_SPEC §2.2 将其列为 reserved（V1.0 不交付）。 | 拉取 instruments 列表核对符号集合。 | 列表共 36 行：28 FX + DXY + XAUUSD + 6 reserved；reserved 行 `enabled=false, canonical=false`，且未进入 `meta.capabilities`。 | 契约表面与“reserved”定位存在歧义；前端若按 `data` 渲染品种表会看到禁用占位行。 | 明确在列表中过滤 reserved，或在 spec 注释说明 disabled 占位行会保留给后续版本。 | 未修复（V1.0 范围外） |
| BUG-008 | P4 | docs/README | README §5 标注后端 “92 tests”，实测后端 102 个用例全部通过，文档数字漂移。 | 对照 README §5 与本次 pytest 汇总。 | README.md:92 `# 92 tests`；实测 `102 passed`（见 QA_REPORT A 节）。 | 文档数字失准，不影响运行。 | 更新为实际数量，或改为不写死具体用例数（如“≥40”）。 | Fixed（二次审计收口） |
| BUG-009 | P4 | backend/ws/dashboard | live 下信封 `meta.status` 硬编码 `"REFERENCE"`，未按条目状态分布取众数；混合/不可用负载可能在信封层被贴错标签（条目级状态仍正确）。 | 阅读 dashboard WS 推送封装。 | `backend/app/ws/dashboard_ws.py:65` `"SIMULATED" if settings.is_demo else "REFERENCE"`；API_SPEC §1 规定列表/矩阵载荷取条目最频繁状态。 | 信封状态与实际数据构成可能不一致；条目内 `status` 未受影响。 | 按条目状态分布推导 `meta.status`，并在存在 UNAVAILABLE 条目时写入 `meta.warnings`。 | Fixed（二次审计收口） |
| BUG-010 | P4 | backend/api/watchlist | `PUT /api/v1/watchlist/order` 未严格按请求符号排序：返回 `sort_order` 有重复，未在请求中的品种仍排在前。 | `PUT /order` body `{"symbols":["XAUUSD","GBPJPY"]}` 后查看返回顺序与编号。 | 返回顺序 `EURUSD, XAUUSD, GBPUSD, GBPJPY, USDJPY`，`sort_order` 出现 0,0,1,1,2 重复。 | 自选排序结果与用户指定顺序不符。 | 严格按入参重排，未入参品种追加末尾并连续重新编号。 | Fixed（二次审计收口） |
| BUG-011 | P4 | backend/core/logging | 日志脱敏过滤器只处理 `str` 类型的 `msg/args`；非字符串参数（如请求头字典）绕过正则。当前密钥走 query 参数，实际风险低。 | 阅读脱敏过滤器实现。 | `backend/app/core/logging.py:16-28` `_redact` 仅对 `str` 生效；`_SECRET_VALUE_RE` 匹配 `key/token/secret/password=值` 形态。 | 若未来把含密钥的 header/mapping 直接传入日志参数，可能漏脱敏。 | 对 mapping/序列参数递归遍历脱敏，覆盖非字符串容器。 | Fixed（二次审计收口） |
| BUG-012 | P4 | tests/e2e / 工具链 | Playwright 未安装于本环境，`tests/e2e/smoke.mjs` 无法复跑；`smoke-results.json` 记录 9/9 通过，但在本环境不可独立验证。 | 检查 `frontend/node_modules`、根 `node_modules` 与依赖声明。 | 前端 `node_modules` 无 `playwright`，仓库无根 `package.json`；`tests/e2e/smoke.mjs` 顶部 `require('playwright')`；`docs/screenshots/*.png` 非空（9 张，40–216 KB）。 | E2E 结论缺少本环境可复跑证据；截图无法由本次审计复核其运行时无报错。 | 将 Playwright 列入 devDependencies 并锁定浏览器安装步骤，或在文档注明 E2E 需额外准备；补一次可复跑的 smoke 记录。 | Fixed（二次审计收口） |
| BUG-013 | P4 | backend/pytest 配置 | 从仓库根目录直接执行 `pytest`（未 `cd backend`、未 `-c` 指定）时 `pytest.ini` 未被加载，asyncio 退回 strict 模式，52 个 API 用例被跳过；按 Makefile `cd backend && pytest` 则 102 全绿。 | 分别在仓库根与 `backend/` 目录执行同一 pytest 命令对比汇总。 | 根目录：`50 passed, 52 skipped`（跳过原因 `async def function and no async plugin installed`）；`backend/` 目录：`102 passed`。证据见 `tests/qa/raw_backend_pytest_rootdir.txt`。 | 调用方式不当时测试被静默跳过，给人“已跑过”的错觉。 | 把 pytest 配置上移到根 `pyproject.toml`，或在文档/Makefile 中强制工作目录；CI 固定 cwd。 | Fixed（二次审计收口） |
| BUG-014 | P4 | backend/api/macro | `macro/series` 行含 API_SPEC 未定义的 `category` 字段（无害扩展，仅记录一致性）。 | 对照 spec §macro/series 字段表与实际响应。 | 实际行额外含 `category: "inflation"`；spec 字段表未列该项。 | 契约表面多出未声明字段；不影响现有功能。 | 把 `category` 补进 API_SPEC，或在后端移除。 | 未修复（V1.0 范围外） |
| BUG-015 | P4 | deployment/compose | `app.depends_on` 引用被 `postgres` profile 门控的 `db` 服务；默认 profile 下 Compose 的解析/警告行为未实机验证（本机无 docker）。 | 静态阅读 `docker-compose.yml`；本机无 `docker` 二进制。 | `docker-compose.yml` `app.depends_on.db.condition=service_healthy`，而 `db` 服务在 `profiles: [postgres]` 下；YAML 可被 `yaml.safe_load` 解析（services: app, db）。 | 默认 profile 下可能出现依赖被忽略/告警；未经容器实机确认。 | 在有 Docker 的机器上验证默认与 postgres 两种 profile；必要时用 profile 兼容的 depends_on 写法并注释。 | 未验证（无 Docker） |

## 复核记录

- 本次审计未修改 `backend/**`、`frontend/**`、`deployment/**` 或其他既有文档；上述问题仅登记在此文件。
- 复跑脚本：`tests/qa/api_audit.py`（黑盒端点）、`tests/qa/algo_check.py`（指标独立重算）。
- 原始输出：`tests/qa/raw/`。


## 二次独立审计缺陷收口（2026-12-03）

| 审计项 | 修复实现 | 验证证据 | 状态 |
|---|---|---|---|
| P1 Twelve Data 限流静默丢弃 | 条件变量令牌桶、240s 有界队列、请求锁去重、stale 标记、失败原因 | `test_28_requests_are_queued_not_dropped`、`test_stale_cache_is_marked_when_queue_times_out` | Fixed |
| P1 断连货币补零排名 | 仅求解 anchor 连通分量；NaN/null、无 rank；覆盖率与分量置信度 | 两分量、孤立货币、部分边、完整图固定样本测试 | Fixed |
| P2-01/02 周线与时间戳 | 排除当前/未来 ISO 周；统一 UTC；周一标签 | `test_weekly_excludes_in_progress_week_and_uses_monday_label` 等 | Fixed |
| P2-03 默认数据复活 | `SystemSetting(seed.defaults.v1)` 首次初始化标记 | `test_deleted_defaults_do_not_resurrect` | Fixed |
| P2-04/05/06 工作区生命周期 | 创建回填 activeId、删除清空、2s 防抖、失败保留未保存 | `terminal.spec.ts` 创建→自动保存→删除 E2E | Fixed |
| P2-07 Charts 2×2 | 默认 2×2，四个独立 symbol | Charts 单测 + E2E | Fixed |
| P2-08 波动率空值 | nullable 类型、所有 UI `—` 兜底 | Volatility/WorkspaceWidgets 单测 + 类型检查 | Fixed |
| P2-09 CORS | 默认本机显式白名单，文档同步 | Settings 默认值与安全文档核对 | Fixed |
| P3-01/02/03/04/05 | 实际求解 as_of、weakest_status、HV Rank、useQueries、timeframe | 后端全套 + 前端全套 | Fixed |
| P3-06/07 E2E/文档 | Playwright devDependency、可复跑配置、README 不写死数量 | 3/3 Chromium E2E | Fixed |

未解决：Docker/PostgreSQL 未实机验证；真实 Twelve Data/FRED 账户的配额、DXY/XAUUSD 可用性仍需真实 Key 验证。无认证，公网/商业部署不通过。

## 修复包复核收口（2026-12-03，第二轮）

| 复核项 | 修复实现 | 验证证据 | 状态 |
|---|---|---|---|
| P1-01 限流允许 52.5 秒内 15 次请求 | Token Bucket 改为严格滑动窗口：任意 60 秒内不超过 `TWELVEDATA_RPM`（默认 8）次 | `test_strict_sliding_window_never_exceeds_eight_per_minute`（模拟时钟，第 9 次必须等到 60s） | Fixed |
| P1-02 `drain_for` 覆盖 Retry-After | 独立 `_blocked_until`，`block_for()` 保存冷却，`acquire()` 每轮先检查冷却 | `test_retry_after_cooldown_is_not_shortened_by_next_acquire`、`test_429_retry_after_delays_the_next_upstream_call` | Fixed |
| P1-03 无每日 800 credits 保护 | `_DailyBudget` 持久化 UTC 日计数（`TWELVEDATA_BUDGET_FILE`），先查预算再排队；用尽返回 stale/明确原因；`/providers/status` 暴露 `budget` | `test_daily_budget_*` 4 项（含重启持久化、跨日重置、不发出上游请求） | Fixed |
| P1 波动率页 168 次上游请求 | 默认只请求当前周期；其他周期按需添加（最多再 2 个），提示每周期约 28 次请求 | `Volatility.spec` 首次挂载仅 1 个 enabled 查询；E2E 首次打开只有 1 个波动率请求 | Fixed |
| P1 覆盖集合变化产生假 change | 集合不一致时 `change=null` + `change_reason=COVERAGE_SET_CHANGED` + `COVERAGE_CHANGED` 警告；新增 `change_comparable` | `test_change_is_suppressed_when_coverage_set_changes`（原有收益不变、仅新增 CHF 连接边） | Fixed |
| P2 强弱页单周期却显示跨周期 | 跨周期对比改为显式添加周期；未满 2 个周期时只显示“当前仅 N 个周期”的空态卡，不绘制假跨周期图 | `Strength.spec`（标题=实际周期数、旧“跨周期快照”文案消失）、E2E | Fixed |

未验证（不变）：Docker/PostgreSQL 未实机验证；真实 Twelve Data/FRED Key 的配额、DXY/XAUUSD 可用性未验证；本地浏览器截图未补，UI 回归以 Chromium E2E 为准。
