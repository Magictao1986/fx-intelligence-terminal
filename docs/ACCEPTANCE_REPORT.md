# 验收报告 — FX Intelligence Terminal V1.0（A8 独立 QA）

> 方法：以下标准仅依据审计人采集的证据判定（复跑测试套件 + 真实 HTTP 实例 + 独立重算）。
> 不使用"基本通过"类结论：每条均为 PASS / FAIL / PARTIAL，并附一行证据指引。
> 缺陷编号交叉引用 `docs/BUG_TRACKER.md`。

## 1. 验收标准

| # | 标准 | 判定 | 证据（一行） |
|---|---|---|---|
| 1 | `cd backend && .venv/bin/python -m pytest` 全绿且用例数 ≥ 40 | **PASS** | `102 passed, 0 failed, 0 skipped`，耗时 26.00s（`tests/qa/raw_backend_pytest.txt`）；102 ≥ 40。附注：未 `cd backend` 的根目录调用会跳过 52 个异步用例（BUG-013）。 |
| 2 | `cd frontend && npm run build` 成功产出 dist | **PASS** | `✓ built in 23.77s`，产出 `dist/index.html` + 带哈希静态资源；`npx tsc --noEmit` 退出码 0（`tests/qa/raw_frontend_build.txt`）。 |
| 3 | uvicorn 启动后：health=ok；candles 带 provenance；strength 8 币种且 Σ≈0；`/` 返回可用前端 HTML | **PASS** | health `status=ok, mode=demo, database=ok`；1D provenance 13/13 字段齐全、无未来时间、volume null；strength 8 币种 `constraint_sum=0.0`；`/` 200 返回引用 `/assets/` 的 `index.html`（`api_audit_demo.txt` B.1/B.3/B.4/B.10）。 |
| 4 | 工作区保存/恢复走真实 API，进程重启后仍在 | **PARTIAL** | 新建/改名工作区 `ws_efeeca` 重启后仍在且保留改名；但被删除的默认工作区/默认自选品种被种子数据在重启时重新插回，**删除不持久**（BUG-001, P2）。 |
| 5 | Demo/live 可切换；demo 数据不被标成真实；不支持周期返回明确错误而非伪造（在 live 模式判定） | **PASS** | live `1h` → 400 `UNSUPPORTED_TIMEFRAME`（supported `[1D,1W]`）；live `providers/status` 无 demo；1D = REFERENCE/flat/volume null；DXY/XAUUSD = UNAVAILABLE, price=null；demo 全量 `SIMULATED` 标记（`api_audit_live.txt` B.12）。 |
| 6 | docs 下 20+ 份文档齐全；测试/部署结论真实；Docker 未实机验证必须写明 | **PASS** | 24 份 `.md`（5 ADR + 19 顶层）；`PROJECT_STATUS.md`/`DEPLOYMENT.md`/`USER_MANUAL.md`/compose 头部均写明容器与 PG 未实机执行，YAML 可解析。附注：README 测试数漂移（BUG-008）、E2E 本环境不可复跑（BUG-012）。 |
| 7 | README 含三条启动命令、局域网访问方法、需补充的 Key 清单（TWELVE_DATA_API_KEY、FRED_API_KEY）及各自解锁内容 | **PASS** | README §1 `make setup/build/run` 三条命令；§2 `start_lan.sh`/绑定 `0.0.0.0:8000`/`hostname -I`；§3 表格列出两个 Key 及解锁的延时分钟级 FX/DXY/XAUUSD 与宏观序列/发布日期。 |

## 2. 缺陷严重级汇总

| 严重级 | 数量 | 编号 |
|---|---|---|
| P0（无法运行 / 严重安全） | 0 | — |
| P1（核心功能错误） | 0 | — |
| P2（重要功能问题） | 1 | BUG-001 |
| P3（一般问题） | 4 | BUG-002, BUG-003, BUG-004, BUG-005 |
| P4（建议 / 文档 / 工具链） | 10 | BUG-006, BUG-007, BUG-008, BUG-009, BUG-010, BUG-011, BUG-012, BUG-013, BUG-014, BUG-015 |

共 15 条缺陷，与 `docs/BUG_TRACKER.md` 一致。

## 3. 阻塞交付评估

- **无 P0、无 P1 缺陷。** 没有任何问题阻塞应用运行、提供 SPA、返回诚实的市场/分析数据，或运行测试套件。
- **P2 BUG-001（删除跨重启不持久）** 是唯一触及验收标准（第 4 条，判定 PARTIAL）的功能问题。它不损坏数据，也不影响新建/更新/恢复；应在 V1.0 签收前修复，但不阻塞本地/内网演示使用。

## 4. 交付结论

**有条件通过（Conditional PASS）。**

- 终端可运行，数据诚信红线成立：无编造的分钟级蜡烛、无合成成交量、DXY/XAUUSD 在无数据源时诚实标记 `UNAVAILABLE`、demo 数据绝不进入 live 响应，且两项独立重算的指标与后端完全一致。
- 建议：现在即可面向本地/可信内网受众交付用于演示与验收评审；将 BUG-001（P2）排入 V1.0 最终收口前修复，并在下一轮维护中处理 P3 项（时间戳格式 BUG-002、周桶完整性 BUG-003、CORS 默认值/文档不符 BUG-004、冷缓存延迟 BUG-005）。

## 5. 复现步骤

```bash
# 后端测试
cd backend && .venv/bin/python -m pytest -rs

# 前端测试 + 构建
cd frontend && npx vitest run && npm run build

# 黑盒审计（先启动实例，例如 demo 跑在 8030）
python tests/qa/api_audit.py --base http://127.0.0.1:8030 --mode demo
python tests/qa/api_audit.py --base http://127.0.0.1:8031 --mode live

# 指标独立重算
python tests/qa/algo_check.py --base http://127.0.0.1:8030 --lookback 30
```


## 二次审计修复验收（2026-12-03）

**结论：报告列出的 P1/P2/P3 代码与测试项已完成；真实供应商账户、Docker/PostgreSQL 仍未验证。**

| 验收项 | 结果 | 证据 |
|---|---|---|
| 28 对限流不静默丢失 | PASS | 28 请求队列单测；coverage 缺失原因与 stale 标记 |
| 断连货币不以 0 排名 | PASS | 两分量/孤立货币/部分边固定样本；null + 无 rank |
| 完整输入量化结果保持 | PASS | 既有量化测试全部通过 |
| 完整周 + UTC 时间戳 | PASS | Frankfurter provider 单测 |
| 默认项删除不复活 | PASS | 同库重复 seed 测试 |
| 工作区创建/自动保存/删除 | PASS | Chromium E2E |
| 2×2 四个图表 | PASS | 单测 + E2E |
| 波动率短历史不崩溃 | PASS | nullable 类型 + null 渲染单测 + tsc |
| CORS 默认收紧 | PASS | 默认仅 8000 本机源，文档一致 |
| 测试可复跑 | PASS | 后端 112、前端 30、E2E 3 |
| Docker/PostgreSQL/真实 Key | NOT VERIFIED | 无对应运行环境/授权凭证 |
| 公网/商业部署 | FAIL（不在 V1.0 范围） | 无认证授权、TLS、依赖安全审计和数据许可验证 |

前后对比：修复前断连货币显示 0 和 #3–#6；修复后显示 `—`、无排名并列出不可识别货币。修复前 2×2 只有两图；修复后默认四个独立面板。修复前工作区新建保存后仍处于新建态；修复后回填 ID，后续保存更新同一记录。

## 修复包复核后验收（2026-12-03）

| 模块 | 判断 | 依据 |
|---|---|---|
| 限流真实 8/分钟 | 通过 | 严格滑动窗口 + 虚拟时钟测试，第 9 次调用在 60s 后 |
| Retry-After 冷却 | 通过 | 独立 `_blocked_until`，429 后 60s 内不发下一次上游请求 |
| 每日 800 credits 本地预算 | 通过 | 持久化 UTC 日计数、阻塞路径、providers/status 暴露 budget |
| 波动率请求预算 | 通过 | 默认 1 个周期；单测 enabled=1；E2E 仅 1 个请求 |
| 强弱变化可比性 | 通过 | 覆盖集合变化时 change=null 且带 `COVERAGE_SET_CHANGED` |
| 强弱页周期标题 | 通过 | 标题显示实际加载周期数；不足 2 个周期不画跨周期图 |
| 回归套件 | 通过 | 后端 123、前端 33、E2E 5 |
| Docker/PostgreSQL | 未验证 | 无 Docker 环境 |
| 真实 Key/供应商配额 | 未验证 | 测试环境无真实 Key |
| 公网/商业部署 | 不通过 | 仍无认证授权 |
