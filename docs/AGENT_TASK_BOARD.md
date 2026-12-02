# 代理任务看板

状态词表：`TODO | IN_PROGRESS | BLOCKED | REVIEW | DONE`。
`DONE` 要求：代码已提交、测试全绿、文档已更新、符合契约、经 QA 评审。
负责人：A0。更新：2026-12-02（最终）。

| ID | 任务 | 负责人 | 优先级 | 依赖 | 状态 | 交付物 | 验收标准 |
|---|---|---|---|---|---|---|---|
| T-000 | 项目脚手架、冻结契约 | A0 | P0 | – | DONE | `docs/API_SPEC.md`, `ARCHITECTURE.md`, `ADR/0001-0005`, `DESIGN_TOKENS.md` | 任何代码之前先发布契约 |
| T-001 | 开源审计 | A1 | P1 | T-000 | DONE | `docs/OPEN_SOURCE_AUDIT.md`, `OPEN_SOURCE_REUSE_PLAN.md` | 真实仓库、许可、活跃度、A/B/C/D 决策 |
| T-002 | 数据源审计 | A2 | P1 | T-000 | DONE | `docs/DATA_SOURCE_AUDIT.md`, `DATA_ARCHITECTURE.md`, `DATA_DICTIONARY.md` | 各 provider 配额/延迟/许可，不可核验处记 UNKNOWN |
| T-003 | 量化引擎 + 测试 | A3 | P0 | T-000 | DONE | `backend/app/quant/*`, `tests/quant/*`, `docs/QUANT_MODELS.md` | 固定样本测试，无前视偏差 |
| T-004 | 后端（API/provider/DB/WS） | A4 | P0 | T-000, T-003 | DONE | `backend/app/*`（不含 quant）, `tests/api,unit,integration`, `docs/API`… | `pytest -q` 全绿，≥40 测试 |
| T-005 | 前端应用 | A5 | P0 | T-000 | DONE | `frontend/*` | `npm run build` OK，9 页面，4 状态 |
| T-006 | 设计系统 + UX 评审 | A6 | P1 | T-000 | DONE | `docs/DESIGN_SYSTEM.md`, `UX_SPEC.md` | 令牌已实现，密度审计 |
| T-007 | 部署 + 安全 | A7 | P1 | T-004, T-005 | DONE | `deployment/*`, `docker-compose.yml`, `Dockerfile`, `Makefile`, `.env.example`, `docs/DEPLOYMENT.md`, `SECURITY_AUDIT.md` | compose YAML 校验通过；未验证项已标注 |
| T-008 | 集成（A0） | A0 | P0 | T-004, T-005 | DONE | `docs/INTEGRATION_LOG.md` | 应用可启动，端点 + UI 已提供 |
| T-009 | 独立 QA | A8 | P0 | T-008 | DONE | `docs/QA_REPORT.md`, `BUG_TRACKER.md`, `ACCEPTANCE_REPORT.md` | QA 重跑测试，缺陷已登记 |
| T-010 | 缺陷修复 | A3/A4/A5 | P0 | T-009 | DONE | 提交 + 复测 | P0/P1 已关闭 |
| T-011 | 最终交付 | A0 | P0 | T-010 | DONE | `README.md`, `USER_MANUAL.md`, `PROJECT_STATUS.md` | 状态如实，Key 清单 |

## 最终状态（2026-12-02）

以上全部任务已关闭。独立 QA（`docs/QA_REPORT.md`）判定 **7/7 验收标准
PASS，唯第 #4 项 = PARTIAL**，因遗留 1 项 P2 缺陷：

* **BUG-001 (P2)** — 删除*默认*工作区或关注列表项不持久：幂等
  种子在下次启动时重新插入默认项。创建/重命名工作区可正确持久。
  修复方向：仅当表为空时播种（或在 `system_settings` 中标记已播种的默认项）。

遗留 P3（非阻塞，记录于 `docs/BUG_TRACKER.md`）：live K 线时间戳序列化为
日期字符串、最后一周不完整并入 `1W` 聚合、默认 CORS 含 `*`、live
冷缓存 `/currency-strength` 扇出 28 次串行上游调用（首次命中约 25 秒）。
