# 集成日志

负责人：A0。仅追加。每次集成事件记录运行了什么、返回了什么。

## 2026-12-02 · I-001 · 脚手架与契约冻结
* 创建仓库目录树（`backend/`, `frontend/`, `deployment/`, `docs/`, `scripts/`, `tests/`, `database/`）。
* 创建 `backend/.venv` 并安装 `backend/requirements.txt` (fastapi 0.115.6, pydantic 2.10.4,
  SQLAlchemy 2.0.36, pandas 2.2.3, numpy 2.2.1, scipy 1.15.0, APScheduler 3.11.0, pytest 8.3.4)。
  Verified: `python -c "import fastapi,pandas,numpy,scipy,sqlalchemy,apscheduler,httpx,pytest"` → ok.
* 冻结 `docs/API_SPEC.md`, `docs/ARCHITECTURE.md`, `docs/ADR/0001-0005`, `docs/DESIGN_TOKENS.md`,
  以及量化接口 `backend/app/quant/__init__.py`。
* 验证 Frankfurter 可达性: `GET /v1/latest?base=EUR&symbols=USD,JPY` →
  `{"amount":1.0,"base":"EUR","date":"2026-12-01","rates":{"JPY":174.37,"USD":1.0907}}`.
* 分派 A3 (quant), A4 (backend), A5 (frontend), A1 (open-source audit), A2 (data audit)，文件归属互斥。A6 (design) 与 A7 (deployment) 受并发上限排队。

## 2026-12-02 · I-002 · 环境限制记录
* 主机无 docker 二进制 → 容器产物已交付但运行时未验证。
* 无 Twelve Data / FRED 凭证 → 这些 provider 须降级为 `UNAVAILABLE`。

## 2026-12-02 · I-003 · 集成验证（A0，实操）
* `pytest` (from `backend/`) → **102 passed**, 0 skipped; `quant` 34 + `api` 52 + `integration` 3 + `unit` 13.
* `npm run build` → success; main chunk 223 kB after route-level splitting; `vitest` 26 passed.
* 启动 uvicorn (demo, isolated DB): health ok, candles carry 13 provenance fields with 1D aligned to
  `00:00:00Z`, currency-strength 8 currencies `constraint_sum=0.0`, `/` and `/charts` 200.
* 持久化: created workspace → `kill -9` → restart → workspace and watchlist survived (WAL recovery).
* Live mode (separate port/DB): `timeframe=1h` → 400 `UNSUPPORTED_TIMEFRAME` `[1D,1W]`;
  `DXY` → `UNAVAILABLE` with `price=null`; no `demo` provider in the list.
* Fixed by A0: added `psycopg[binary]==3.2.3` (PostgreSQL URL scheme is `postgresql+psycopg://`);
  documented control-plane `meta.status="LIVE"` rule in API_SPEC; corrected DEPLOYMENT/`.env.example`.
* A5 ran real-Chromium smoke: 9/9 routes, 0 console errors, screenshots in `docs/screenshots/`.
* A8 independent QA: P0/P1 = 0, one P2 (BUG-001 default-reseed), four P3, ten P4.

## 2026-12-02 — 真实 Key 接入与数据链路修正（live 模式）

- 配置 `DATA_MODE=live` + `TWELVE_DATA_API_KEY` / `FRED_API_KEY`（仅存于 `.env`，已被 `.gitignore` 忽略）。
- Twelve Data 适配器加入令牌桶（默认 8 credits/min，`TWELVEDATA_RPM` 可调）、55s 报价缓存、429 `Retry-After` 退避；报价缓存 TTL 在 live 模式提升到 60s。
- 路由修正：`1D/1W` 走 Frankfurter（一次请求覆盖全部货币对，保留免费额度给日内）；`1m–4h` 走 Twelve Data；`DXY`/`XAUUSD` 由独立适配器占用供应商符号，不再与 FX 重复路由。
- 供应商请求统一附加 `timezone=UTC`，修复 K 线时间戳出现“未来时间”的问题；K 线顺序修正为升序。
- 安全修复：供应商异常信息不再包含请求 URL（此前会把 `apikey` 暴露到 `/api/v1/providers/status`），仅保留 `HTTP <status>`。
- CFTC：本机网络 403，加入 15 分钟失败退避，避免每次状态轮询重复拉取；保持 `UNAVAILABLE`。
- 实测：`EURUSD/GBPUSD 1h` 返回 DELAYED OHLC；`XAUUSD` 约 3608.8 DELAYED；FRED 12 条序列可读；`DXY` 供应商 404（免费档不提供），保持 UNAVAILABLE 且无合成替代。
- 回归：`pytest` 102 passed；`npm run build` 成功；`/` 200。
