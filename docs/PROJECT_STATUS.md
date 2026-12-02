# 项目状态

| 字段 | 值 |
|---|---|
| 项目 | FX Intelligence Terminal V1.0 |
| 仓库根目录 | `/home/user/Doubao/chats/38457962135291906/fx-intelligence-terminal` |
| 日期 | 2026-12-02 |
| 阶段 | P6 交付（QA 已完成，1 项 P2 待修） |
| 构建主机 | Linux 2 vCPU / 4 GB, Python 3.12.11, Node 22.23.4, **无 docker 守护进程** |

## 目的

本地优先、可局域网访问的外汇与跨资产分析终端：货币强弱、多周期图表、相关性、波动率、宏观/COT、关注列表、保存的工作区。
数据诚实优先于功能完备——每个数字都可追溯到 provider、时间戳与状态。

## 已冻结决策

* 模块化单体，单端口 8000（API + 静态 SPA）。ADR-0001。
* 默认 SQLite，兼容 PostgreSQL。ADR-0002。
* 封闭的数据状态枚举 + provider 能力矩阵，不合成 K 线。ADR-0003。
* React/Vite/Tailwind/lightweight-charts/ECharts/react-grid-layout。ADR-0004。
* 强弱 = 对数收益上的 WLS，ΣS=0；相关性基于收益；Wilder ATR/RSI。ADR-0005。

## 工作分解

见 `docs/AGENT_TASK_BOARD.md`。当前波次：A3 量化、A4 后端、A5 前端、A1 开源
审计、A2 数据审计在独占文件归属下并行；A6 设计与 A7 部署受并发上限排队。

## 环境限制（最终报告中须复述）

1. **本机未安装 Docker。** `Dockerfile` / `docker-compose.yml` 已交付并
   静态校验（YAML 解析 + 命令合理性检查），但**未执行**。
2. **无 `TWELVE_DATA_API_KEY`、无 `FRED_API_KEY`。** 这些 provider 已实现但被禁用；
   其品种/序列返回 `UNAVAILABLE` 并附说明。
3. 无 Key 时仅 Frankfurter（ECB 每日参考汇率）可验证可达。
4. CFTC 批量 CSV 可达性不稳定；失败降级为 `UNAVAILABLE`。

## 完成定义

`pytest -q` 全绿（≥40 个测试），`npm run build` 产出 `dist/`，单个 uvicorn 进程同时提供 API
+ UI，工作区重启后持久保留，demo/live 切换绝不误标数据，文档齐全，
独立 QA 报告归档且无遗留 P0/P1。
