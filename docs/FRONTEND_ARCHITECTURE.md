# Frontend Architecture — FX Intelligence Terminal V1.0

> 本文描述 `frontend/` 已落地实现的真实结构与数据流，对应 A5 交付物。
> 契约来源：`docs/API_SPEC.md`（冻结）、`docs/DESIGN_TOKENS.md`（冻结）、`docs/ARCHITECTURE.md §6`。

## 1. 目录结构树

```
frontend/
├── index.html
├── package.json
├── vite.config.ts            # dev proxy: /api, /ws → 127.0.0.1:8000；vitest 配置
├── tsconfig.json
├── tsconfig.node.json
├── postcss.config.js
├── tailwind.config.js
├── README.md
└── src/
    ├── main.tsx              # QueryClient、BrowserRouter、initWs()（非阻塞）
    ├── App.tsx               # 路由表（AppLayout 包裹 9 条路由）
    ├── vite-env.d.ts
    ├── api/
    │   ├── client.ts         # 统一 fetch：信封解析、meta 附加、ApiError 转换
    │   ├── hooks.ts          # TanStack Query 封装全部端点 + 写操作 mutation
    │   ├── types.ts          # 与 API_SPEC 逐字对齐的领域类型
    │   └── ws.ts             # /ws/market、/ws/dashboard，指数退避重连，写回 cache
    ├── store/
    │   ├── theme.ts          # Zustand：布局主题（terminal/modern），localStorage 持久化
    │   └── capabilities.ts   # Zustand：周期能力矩阵 store
    ├── lib/
    │   ├── async.ts          # Query 结果 → AsyncBoundary 四态映射
    │   ├── format.ts         # FX 5dp / JPY 3dp、百分比、时间戳、涨跌着色
    │   ├── indicators.ts     # 纯函数：EMA/SMA/RSI/MACD/ATR/BB/滚动相关
    │   ├── timeframes.ts     # 周期清单、主流品种、强弱币种常量
    │   └── chartTheme.ts     # 从 CSS 变量读取图表配色
    ├── styles/
    │   ├── tokens.css        # 双主题 CSS 变量（terminal 默认 / modern 覆盖）
    │   └── app.css           # Tailwind 指令、等宽数字、密度、焦点、滚动条、tooltip
    ├── components/
    │   ├── StatusBadge.tsx   # 7 状态徽章（图标+文字+tooltip，不只靠颜色）
    │   ├── AsyncBoundary.tsx # loading/empty/error/unavailable/ready 四态封装
    │   ├── ui/               # Button, Card, DataTable, Select, Tabs, Tooltip,
    │   │                     # EmptyState, ErrorState, Skeleton
    │   ├── layout/           # AppLayout, Sidebar, TopBar, DemoBanner
    │   ├── charts/           # EChart（ECharts 封装）, ChartPanel（lightweight-charts）
    │   └── widgets/          # QuoteTable, WorkspaceWidgets
    ├── pages/                # 9 个页面，单文件最大 248 行（≤400 行约束内）
    └── tests/                # Vitest + RTL，7 个 spec 文件 / 26 个用例
```

## 2. 路由表

路由在 `src/App.tsx` 中由 `AppLayout`（侧边栏 + 顶栏 + Demo 横幅 + `<Outlet/>`）统一包裹。

| 路径 | 页面组件 | 文件 | 主要数据来源 |
|---|---|---|---|
| `/` | `Dashboard` | `pages/Dashboard.tsx` | health、strength、quote(DXY/XAUUSD)、quotes、volatility、correlation、macro/series、providers、watchlist |
| `/strength` | `Strength` | `pages/Strength.tsx` | `currency-strength`（多周期快照） |
| `/charts` | `Charts` | `pages/Charts.tsx` | `market/candles` + 本地指标计算 |
| `/correlation` | `Correlation` | `pages/Correlation.tsx` | `correlation` + 双品种 candles 本地滚动相关 |
| `/volatility` | `Volatility` | `pages/Volatility.tsx` | `volatility`（多周期） |
| `/macro` | `Macro` | `pages/Macro.tsx` | `macro/series`、`macro/observations`、`cot` |
| `/watchlist` | `Watchlist` | `pages/Watchlist.tsx` | `watchlist` CRUD + quotes/strength/volatility/correlation 摘要 |
| `/workspace` | `Workspace` | `pages/Workspace.tsx` | `workspaces` CRUD + 各 widget 摘要 hooks |
| `/system` | `System` | `pages/System.tsx` | `providers/status`、`market/instruments` 能力矩阵 |

## 3. 数据层

### 3.1 信封解析（`api/client.ts`）

`request<T>(path, options)` 是唯一的网络出口：

1. 拼接 URL（`VITE_API_BASE` 前缀，默认同源），携带 `Content-Type: application/json`。
2. 读取响应体；非 2xx 时把 `{error:{code,message,detail}}` 抛成 `ApiError`
   （字段：`code`、`message`、`detail`、`httpStatus`），错误不被吞掉。
3. 2xx 时解析统一信封，返回 `{ data: T, meta: EnvelopeMeta }`；`meta` 缺省兜底为
   `status=UNAVAILABLE / provider=unknown / warnings=[]`，并透传 `status_counts`、`capabilities`。

`api.get / post / put / del` 是薄封装。

### 3.2 TanStack Query hooks（`api/hooks.ts`）

- 每个端点一个 hook，`queryKey` 集中在 `queryKeys` 工厂；`staleTime=30_000`、`retry=1`、
  `refetchOnWindowFocus=false`。
- 查询返回 `UseQueryResult<{data, meta}>`；组件通过 `query.data.data` 取载荷、
  `query.data.meta` 取溯源信息，`query.error` 取 `ApiError`。
- 写操作：`useAddWatchlist / useRemoveWatchlist / useReorderWatchlist / useSaveWorkspace /
  useDeleteWorkspace`，成功后 `invalidateQueries` 刷新对应缓存。
- `useInstruments` 在拿到响应后通过 `useEffect` 把 `meta.capabilities` 写入能力矩阵 store。

### 3.3 组件消费链路

```
client.request()  →  hooks.useXxx() (Query cache)  →  page/widget  →  AsyncBoundary 四态
        ↑                                                          │
        └──────────────────── WS 增量写回 cache（见 §6） ←──────────┘
```

`lib/async.ts` 的 `boundaryStatus(query, isEmpty?)` 把 query 状态映射为
`loading / empty / error / unavailable / ready`；`boundaryError` 提取 `{message, code}`。

## 4. 状态管理

### 4.1 Zustand 切片

| Store | 文件 | 职责 | 持久化 |
|---|---|---|---|
| `theme` | `store/theme.ts` | 布局主题 `terminal \| modern`；`setMode / toggle`；写入时同步 `<html data-theme>` | `localStorage` 键 `fx-terminal.theme`，启动时读取恢复 |
| `capabilities` | `store/capabilities.ts` | 品种 → `{timeframes, native, aggregated, provider, status}` 矩阵；`isSupported / timeframesOf / statusOf / entryOf` | 内存态，启动后由 `useInstruments` 填充 |

### 4.2 服务端状态（不走 Zustand）

关注列表与工作区属于服务端资源，保存在 **TanStack Query cache** 中：
- 读：`useWatchlist`、`useWorkspaces`；
- 写：对应 mutation，成功后失效缓存重拉；
- 前端本地仅保留临时 UI 态（如工作区当前拖拽中的 widget 数组、选中品种、周期等）。

## 5. 能力矩阵如何驱动周期禁用

1. 应用启动后 `useInstruments()` 请求 `GET /api/v1/market/instruments`，
   `meta.capabilities` 进入 `capabilities` store。
2. 周期选择器（`Tabs`）对每个周期调用 `cap.isSupported(symbol, tf)`：
   - 不支持 → `disabled`，并通过 `tip` 展示“该数据源不支持此周期”；
   - 矩阵未加载前不做禁用（避免首屏误杀）。
3. `UNAVAILABLE` 品种的 `timeframes` 为空数组，因此其全部周期不可选；
   前端不会对必然 400 的周期发出请求。
4. `/system` 页面用同一份矩阵渲染品种 × 周期的 ✓/— 能力表。

## 6. WebSocket 如何写回 Query cache

`api/ws.ts` 在 `main.tsx` 中 `initWs(queryClient)` 初始化，**不阻塞首屏**：

- 两条连接：`/ws/market`（逐品种报价，可 subscribe/unsubscribe/ping）、
  `/ws/dashboard`（10s 级聚合推送：quotes、strength、providers）。
- 断线按指数退避重连（1s 起，上限 30s）；`WebSocket` 不可用时静默跳过。
- `closeWs()`（页面 `beforeunload` 触发）置停止标志并关闭两条连接；停止后 `onclose`
  不再调度退避重连，避免卸载后残留重连循环。
- 收到 `type=quote`：`setQueryData` 写单品种报价 key，并合并进 bulk quotes 缓存。
- 收到 `type=dashboard`：合并 `quotes`，把 `strength` 写入对应周期的 strength 缓存。
- 写回只更新缓存数据，不绕过 Query 的 stale/retry 语义；REST 与 WS 共用同一套 hooks 读取。

## 7. 主题与密度实现

### 7.1 CSS 变量 + `data-theme`

`styles/tokens.css`：

- `:root`（默认 Terminal 深色）定义全部冻结 token：`--bg-base #0B0E11`、`--bg-panel #12161B`、
  `--bg-panel-alt #171C22`、`--border-subtle #232A33`、`--text-primary #E6EAF0`、
  `--text-secondary #9AA5B4`、`--text-muted #66707E`、`--accent-primary #38BDF8`、
  `--semantic-up #16C784`、`--semantic-down #EA3943`、`--semantic-warn #F5A524`、
  `--semantic-unavailable #6B7280`、`--semantic-simulated #C084FC`。
- `[data-theme='modern']` 覆盖为浅色：`--bg-base #F6F7F9`、`--bg-panel #FFFFFF` 等，
  涨跌/警告/不可用语义色保持一致。
- `tailwind.config.js` 把颜色映射到这些变量（`bg-base / panel / line / ink / accent / up / down …`），
  两套主题共用同一套页面组件与数据 hooks，**不复制业务逻辑**。

### 7.2 密度

- 终端：表格行高 `--row-height: 28px`，面板头 32px，图表最小高度 260px，圆角 6px。
- 现代：行高 32px，卡片内边距 16px，圆角 10px。
- 数字统一等宽字体 + `tabular-nums`；绿/红仅用于涨跌方向，不做装饰。

### 7.3 无障碍

状态徽章同时渲染图标、文字与 tooltip；表格表头 `scope="col"`、首列 `scope="rowheader"`；
焦点 `:focus-visible` 使用 accent 描边；窄屏 768–1024 栅格降列。

## 8. 构建产物与单端口部署

- 开发：`npm run dev`（Vite :3000），proxy 转发 `/api`、`/ws` 到后端 :8000。
- 生产：`npm run build` 输出到 `frontend/dist/`（`index.html` + `assets/*.js|css`）。
- 部署：按 `ARCHITECTURE §1`，FastAPI 把 `dist/` 挂载在站点根路径 `/`，SPA fallback 由后端处理；
  浏览器只访问一个端口（:8000），前端不直连任何上游行情厂商，也不持有 API Key。
- 代码分割：9 个页面在 `App.tsx` 全部 `React.lazy()` + `<Suspense>`（fallback `Skeleton`）；
  `vite.config.ts` 的 `manualChunks` 把两个重库独立成懒加载 chunk：`echarts`、`charts-lwc`
  （lightweight-charts）。React / react-router / TanStack Query / Zustand 及 `react-grid-layout`
  保留在默认 bundle（rgl 与其 CJS 依赖随 `Workspace` 页面 chunk 加载），避免跨 chunk 的 React
  命名空间绑定失效。
- 本次构建实测产物（`npm run build`）：

  | chunk | 体积 | gzip | 加载时机 |
  |---|---|---|---|
  | `index-*.js`（主入口，含 React/router/Query/Zustand） | 223.35 kB | 71.69 kB | 首屏 |
  | `echarts-*.js` | 1,034.91 kB | 343.41 kB | 懒加载（相关性/波动率/宏观页） |
  | `charts-lwc-*.js` | 162.40 kB | 51.79 kB | 懒加载（K 线图表页） |
  | `Workspace-*.js`（含 react-grid-layout） | 85.21 kB | 28.83 kB | 懒加载（工作区页） |
  | 各页面 chunk | 4.02 – 8.98 kB | 1.79 – 3.10 kB | 路由级懒加载 |
  | CSS（`index` + `Workspace`） | 15.46 kB | 4.30 kB | 首屏 / 随页 |

  分割前的单 JS bundle 为 1,557.01 kB（gzip 511.89 kB）；分割后主入口 chunk 223.35 kB
  （gzip 71.69 kB），低于 700 kB 目标，重库不进入首屏。

## 9. 已知限制（基于当前实现）

1. **成交量**：现货外汇无统一成交量，`v` 全为 `null` 时隐藏成交量面板并显示说明，不合成虚拟量。
2. **强弱历史曲线**：后端契约未提供历史强弱数组，页面以多周期快照序列呈现曲线，非逐笔历史回放。
3. **工作区 widget**：为轻量摘要版（mini 列表/卡片），完整交互图表在对应专题页面。
4. **图表按需加载**：ECharts / lightweight-charts 已拆为懒加载 chunk，不进入首屏；
   但两者仍是全量引入（未做 ECharts 按需注册 / tree-shaking），重库单 chunk 体积偏大，后续可继续裁剪。
5. **多图十字光标联动**：基于 `setCrosshairPosition` 广播时间戳；跨品种时间轴不一致时，
   超出范围的位置会被静默忽略。
6. **宏观国家对比**：按序列名称关键词匹配美/欧/英/日利率序列；无可用序列时显示占位，不编造数值。
7. **E2E**：项目根 `tests/e2e/smoke.mjs` 为 Playwright 冒烟脚本，遍历 9 条路由，采集
   console error / pageerror / 4xx-5xx 请求并断言关键内容，截图落 `docs/screenshots/`；
   最近一轮实测 9/9 通过、零 console error、零 pageerror、零失败请求。浏览器驱动优先用
   Playwright 托管 Chromium，revision 不匹配时回退系统 Chromium（`CHROMIUM_PATH` 可覆盖）。
