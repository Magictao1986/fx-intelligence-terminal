# FX Intelligence Terminal — Frontend

React 18 + TypeScript + Vite + Tailwind CSS + React Router + TanStack Query v5 + Zustand +
lightweight-charts + ECharts + react-grid-layout。

## 技术栈（冻结）

| 类别 | 选型 |
|---|---|
| 框架 | React 18 + TypeScript（strict） |
| 构建 | Vite 5 |
| 样式 | Tailwind CSS 3 + CSS 变量（双主题） |
| 路由 | React Router 6 |
| 服务端状态 | TanStack Query v5（staleTime 30s，retry=1，错误不吞） |
| 客户端状态 | Zustand（主题/布局、能力矩阵） |
| K 线 | lightweight-charts 4 |
| 统计图 | ECharts 5 |
| 拖拽工作区 | react-grid-layout 2 |

不引入 Ant Design / MUI 等重型 UI 库；通用组件在 `src/components/ui/` 自建。

## 目录

```
frontend/
├── index.html
├── package.json
├── vite.config.ts        # dev proxy: /api, /ws → 127.0.0.1:8000
├── tsconfig.json
├── postcss.config.js
├── tailwind.config.js
└── src/
    ├── main.tsx          # QueryClient + 路由 + WS 初始化（非阻塞）
    ├── App.tsx           # 9 条路由
    ├── api/              # client.ts / hooks.ts / types.ts / ws.ts
    ├── components/        # StatusBadge, AsyncBoundary, ui/, layout/, charts/, widgets/
    ├── pages/            # 9 个页面，单文件 ≤ 248 行
    ├── store/            # theme.ts, capabilities.ts
    ├── lib/              # format, indicators, timeframes, chartTheme, async
    ├── styles/           # tokens.css, app.css
    └── tests/            # Vitest + RTL
```

## 开发启动

```bash
cd frontend
npm install
npm run dev            # http://localhost:3000
```

- dev server 端口 `3000`，Vite proxy 把 `/api` 与 `/ws` 转发到后端 `http://127.0.0.1:8000`
  （可用环境变量 `VITE_API_PROXY_TARGET` 覆盖）。
- 浏览器直连后端时，设置 `VITE_API_BASE`（例如 `http://127.0.0.1:8000`）。
- 后端未启动也能完成构建；页面进入 error/unavailable 四态展示。

## 构建

```bash
npm run build          # 产出 dist/（Vite，不跑 tsc；类型检查见下）
npm run typecheck      # tsc --noEmit
npm run test -- --run # 或 npx vitest run
```

## 与后端联调

1. 启动后端（FastAPI，端口 8000），确认 `GET /api/v1/health` 返回信封 `{data, meta}`。
2. 前端所有请求走 `src/api/client.ts`：解析统一信封、把 `meta`（status/provider/generated_at/warnings/capabilities）
   附加到结果；非 2xx 把 `{error:{code,message,detail}}` 转成带 `code` 的 `ApiError`。
3. 启动时拉取 `GET /api/v1/market/instruments`，将 `meta.capabilities` 写入能力矩阵 store，
   所有周期选择器据此禁用不支持的周期并给出 tooltip。
4. WebSocket：`/ws/market`（逐品种报价）、`/ws/dashboard`（聚合推送），指数退避重连，
   增量直接写回 Query cache，不阻塞首屏。
5. 字段名、状态枚举、错误码以 `docs/API_SPEC.md` 为准，前后端逐字对齐。

## 测试

```bash
npx vitest run
```

覆盖：StatusBadge 7 状态渲染、ApiError 信封解析、能力矩阵禁用周期、AsyncBoundary 四态、
报价表/关注列表渲染、FX/JPY 数字精度、主题切换持久化。

## E2E 手动清单（Playwright 未强制安装）

- [ ] `npm run dev` 打开 `http://localhost:3000`，侧边栏 9 个路由全部可达，无 "Coming soon"。
- [ ] Demo 模式下顶部出现红色常驻条 `SIMULATED DATA — 仅用于开发与演示，非真实行情`。
- [ ] 每个数据卡片标题栏：状态徽章 + provider + as-of 时间；状态不只靠颜色（有图标+文字）。
- [ ] Dashboard：强弱榜、DXY/XAUUSD 卡片、主要货币对报价表、波动率 Top/Bottom、3×3 相关性缩略图、
      宏观最新值、数据源状态灯、关注列表快照均渲染；DXY/XAUUSD 为 UNAVAILABLE 时显示“暂无真实数据源”，
      不出现 0 价或空图表冒充。
- [ ] 货币强弱：周期切换对数据源不支持的周期置灰并提示；强弱表/条形/曲线/热力图正常；
      口径说明注明“不是 DXY”。
- [ ] K 线页：品种下拉、周期切换按能力矩阵禁用；EMA/SMA/BB 开关生效；RSI/MACD/ATR 副图切换；
      1×2 与 2×2 布局切换；十字光标跨图联动；成交量全为 null 时隐藏成交量面板并显示说明。
- [ ] 相关性：矩阵配色蓝→白→红（无紫/靛蓝）；品种多选 ≥2；窗口 20/50/100/200/自定义；
      Pearson/Spearman 切换；tooltip 显示配对样本量；双品种 60 期滚动曲线。
- [ ] 波动率：排名表（ATR%、HV 年化、百分位、rank、变化）、横向对比、HV 百分位热力图、周期切换。
- [ ] 宏观 + COT：序列列表 UNAVAILABLE 时显示所需 Key；观测期与发布日分别标注；
      美/欧/英/日利率对比；COT 表含 Commercial/Non-Commercial/Non-Reportable 多空净、周变化、百分位，
      标注报告日与发布日。
- [ ] 关注列表：添加（未知品种显示后端错误码）、删除、拖拽排序后调用 `PUT /watchlist/order`；
      行内价格/涨跌幅/基准币强弱/ATR%/相关性摘要。
- [ ] 工作区：组件库添加/删除 widget；拖拽与缩放；保存到后端、切换工作区恢复、恢复默认布局、
      导出/导入 JSON。
- [ ] 系统状态：Provider 表字段完整；DATA_MODE 三模式说明；周期能力矩阵 ✓/—。
- [ ] Terminal / Modern 两套布局切换，刷新后持久化；两套页面组件与数据 hooks 共用，无业务逻辑复制。
- [ ] 窄屏（768–1024）栅格降列可用；表格 `scope`、焦点可见、状态文字+图标齐全。

## 已知限制

- 现货外汇无统一成交量；所有 `v` 为 `null` 时隐藏成交量面板。
- 强弱历史曲线目前为跨周期快照序列（后端契约未提供历史强弱数组）。
- 工作区 widget 内容为轻量摘要版，完整图表在对应专题页面。
- ECharts/lightweight-charts 未做按需打包裁剪，首屏体积以 `npm run build` 产物为准。
