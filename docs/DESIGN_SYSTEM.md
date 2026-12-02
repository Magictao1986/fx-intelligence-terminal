# FX Intelligence Terminal V1.0 — Design System

> Owner: A6 UI/UX Designer. Status: **DRAFT v1.0** (tokens frozen by A0).
> 唯一配色/字号/间距来源：`docs/DESIGN_TOKENS.md`。本文件只做细化与落地契约，**不得新增第二套色板**。
> 前端实现：A5 按本文件写 Tailwind config + CSS 变量；路由与状态枚举以 `docs/API_SPEC.md` 为准。
> 组件 props 契约为 TypeScript 类型草案，A5 可在不改变语义的前提下补全类型导入。

---

## 1. 设计原则

以下 6 条为可执行规则，评审与验收逐条对照。

1. **每个数字都可追溯**：任何展示数值的组件头部必须同时携带「状态徽章 + 数据源 provider + as-of 时间戳」；缺任一来源时，数值以 `null` 形式进入 `UnavailableState`，禁止用估算值填充。
2. **方向色只表涨跌，状态不只靠颜色**：`up/down` 绿红仅用于价格与指标的涨跌方向，不做装饰底色；所有状态（LIVE/DELAYED/EOD/REFERENCE/HISTORICAL/SIMULATED/UNAVAILABLE）必须同时呈现 **图标 + 文字标签 + 徽章描边**，色盲用户可仅凭文字与图标分辨。
3. **扫读优先于装饰**：数字一律 `tabular-nums` 等宽数字、右对齐、涨跌符号占固定位；终端密度行高 28px，避免斜体、阴影渐变与大面积插画干扰盯盘。
4. **诚实降级，不插值不合成**：缺值、断供、周期不支持时，界面显式呈现空态/不可用态与原因说明；图表不补画虚线伪装连续序列，成交量 `null` 时不绘制合成量柱。
5. **同一组件，两套密度**：Terminal（深色紧凑、表格优先）与 Modern（浅色卡片、留白优先）共用同一组件 API，差异全部由 CSS 变量与 `data-density` 属性驱动，不允许分叉成两套组件。
6. **可访问性是默认项**：正文对比度 ≥4.5:1；所有可交互元素键盘可达；焦点环样式统一；状态变化同时更新 `aria-label`，不仅改变颜色。

---

## 2. 色彩

### 2.1 Token 引用（冻结，不可推翻）

#### 2.1.1 Professional Terminal（深色，默认）

| Token | Hex | 语义用途 |
|---|---|---|
| `bg.base` | `#0B0E11` | 应用背景，页面最底层 |
| `bg.panel` | `#12161B` | 面板 / 卡片底色 |
| `bg.panelAlt` | `#171C22` | 表头、行 hover、中性分区底色 |
| `border.subtle` | `#232A33` | 1px 分隔线、卡片描边 |
| `text.primary` | `#E6EAF0` | 数值、主文字 |
| `text.secondary` | `#9AA5B4` | 标签、次级说明 |
| `text.muted` | `#66707E` | 时间戳、提示文字（仅非关键信息） |
| `accent.primary` | `#38BDF8` | 焦点环、链接、选中态、正相关 |
| `accent.warm` | `#F5A524` | 注意 / 过期数据 |
| `semantic.up` | `#16C784` | 价格上涨（仅方向） |
| `semantic.down` | `#EA3943` | 价格下跌（仅方向） |
| `semantic.warn` | `#F5A524` | 警告、REFERENCE 徽章 |
| `semantic.info` | `#38BDF8` | 信息类徽章 |
| `semantic.unavailable` | `#6B7280` | UNAVAILABLE、禁用态 |

#### 2.1.2 Modern Dashboard（浅色）

| Token | Hex | 语义用途 |
|---|---|---|
| `bg.base` | `#F6F7F9` | 页面背景 |
| `bg.panel` | `#FFFFFF` | 卡片底色 |
| `border.subtle` | `#E3E7ED` | 1px 分隔线 |
| `text.primary` | `#0F172A` | 主文字与数值 |
| `text.secondary` | `#5B6675` | 次级标签 |
| `accent.primary` | `#0EA5E9` | 焦点、选中、链接 |
| `up/down/warn/unavailable` | 同深色 | 语义色两版共用 |

### 2.2 语义用法规则

- **amber `#F5A524`**：仅用于延时/参考类数据状态（DELAYED、REFERENCE）、stale 过期标记、非阻断性警告；不得用于价格涨跌，不得做大面积背景。
- **slate（`text.secondary` / `bg.panelAlt`）**：中性、无方向含义，用于 EOD、HISTORICAL 徽章、禁用次要文字、中性零值基准线；不承载好坏判断。
- **accent sky**：焦点、选中导航、链接、正相关发散色阶、十字光标；不与涨跌色混用表达方向。
- **magenta `#C084FC`**：唯一例外状态色，**只**用于 SIMULATED 模拟数据徽章与顶部演示横幅；严禁进入品牌色板、图表分类色或渐变。
- **禁止**：靛蓝（indigo）、紫色（purple）系品牌色；绿红配色之外的方向隐喻；暗色背景上的纯黑文字。

### 2.3 七种数据状态徽章精确样式

徽章结构：`<图标> <文字标签>`，圆角 6px，1px 描边，11px 等宽数字字体；图标与文字缺一不可。底色为语义色 8%–10% 透明度叠加在 `bg.panel` 上。

| Status | 底色 | 边框 | 文字 | 图标（线性/字形） | 额外规则 |
|---|---|---|---|---|---|
| `LIVE` | `up` 10% | `up` 实线 1px | `up` | 实心圆点 `●` / lucide `signal` | hover  tooltip：实时行情，数据源已验证为真实推送 |
| `DELAYED` | `warn` 10% | `warn` 实线 1px | `warn` | 半弧 `◐` / lucide `clock` | tooltip：延时行情，通常延迟 10–15 分钟 |
| `EOD` | `bg.panelAlt` | `border.subtle` | `text.secondary` | 实心方块 `■` / lucide `square` | tooltip：日终数据，收盘后定稿 |
| `REFERENCE` | 透明（panel 上） | `warn` 50% 描边 | `warn` | 菱形 `◈` / lucide `gem` | 仅描边不填色；tooltip：官方/央行日度参考价，非实时报价 |
| `HISTORICAL` | `bg.panelAlt` | `border.subtle` | `text.secondary` | 层叠线 `▤` / lucide `layers` | tooltip：历史数据，用于回测与长周期分析 |
| `SIMULATED` | `#C084FC` 8% | `#C084FC` 实线 | `#C084FC` | 星芒 `✦` / lucide `sparkles` | 页面顶部必须同时出现演示横幅；tooltip：模拟数据，仅用于开发演示，非真实行情 |
| `UNAVAILABLE` | 透明 | `unavailable` 虚线 1px | `unavailable` | 破折号 `—` / lucide `minus` | 徽章内不显示数值；虚线为必备视觉线索 |

### 2.4 图表分类色序列（8 色，色盲可辨，不含紫/靛）

按序列顺序循环分配给多序列折线/条形；相邻序列不得同色。

| 序 | Hex | 名称 | 备注 |
|---|---|---|---|
| 1 | `#38BDF8` | Sky | 主序列、accent |
| 2 | `#16C784` | Emerald | 正向序列 |
| 3 | `#F5A524` | Amber | 第三序列 |
| 4 | `#EA3943` | Red | 负向/警示序列 |
| 5 | `#2DD4BF` | Teal | 与 Sky 拉开明度差 |
| 6 | `#F97316` | Orange | 与 Amber 拉开色相 |
| 7 | `#84CC16` | Lime | 亮色补位 |
| 8 | `#94A3B8` | Slate | 中性兜底序列 |

### 2.5 相关性发散色阶（-1 … +1，红负 / 天蓝正 / 灰零）

用于相关性热力图与货币强弱发散条形；零值为中性 slate，禁止使用紫色系表示正负两端。

| r 值 | 深色端色 | 浅色端色 | 文字色（取高对比） |
|---|---|---|---|
| -1.00 | `#EA3943` | `#B91C2A` | `#FFFFFF` |
| -0.50 | `#F28A8E` | `#F5B5B8` | `#0F172A` |
| -0.25 | `#F8C6C8` | `#FBE4E5` | `#0F172A` |
|  0.00 | `#1E242C`（panelAlt） | `#E5E9EF` | `text.secondary` |
| +0.25 | `#BFE6F7` | `#E0F2FB` | `#0F172A` |
| +0.50 | `#7ED2F2` | `#BAE6FD` | `#0F172A` |
| +1.00 | `#38BDF8` | `#0EA5E9` | `#0B0E11` |

单元格内必须显示数值（2dp）；底色与数值文字对比度不足 4.5:1 时，文字改用表中规定的高对比色。

---

## 3. 字体与数字排版

### 3.1 字体族

- **UI 文字**：`-apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`
- **数字与代码**：`"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace`，所有数值容器加 `font-variant-numeric: tabular-nums`。

### 3.2 字号阶梯（冻结，不得新增中间档）

| 级别 | 字号 | 行高 | 字重 | 用途 |
|---|---|---|---|---|
| micro-label | 11px | 16px | 500，大写，letter-spacing .04em | 字段标签、表头辅助 |
| table | 12px | 18px | 400 | 表格单元格、徽章 |
| body | 13px | 20px | 400 | 正文、面板说明 |
| section-title | 15px | 22px | 600 | 面板标题 |
| page-title | 20px | 28px | 600 | 页面大标题 |
| kpi-value | 28px | 32px | 600，等宽 | KPI 大数字 |

### 3.3 数字对齐规则

1. 所有数值列右对齐，整数位与小数位按 `tabular-nums` 纵向对齐；负号与 `+/-` 符号占固定 1ch 槽位。
2. 涨跌色只染数值与三角箭头，**不染**整行背景；flat（变化为 0）用 `text.secondary`，不上色。
3. 精度规则（与 `lib/format.ts` 一致）：
   - 普通货币对：5 位小数；JPY 结尾货币对：3 位小数。
   - 指数 / 跨资产（DXY、XAUUSD、US10Y 等）：2 位小数。
   - 百分比：2 位小数 + `%`；强度/相关系数：2 位小数；概率/置信度：0–100 整数百分号。
4. 大数字缩写：KPI 次级数值可缩写为 `1.24K / 3.86M / 1.09B`；缩写值旁边保留原始精度，hover tooltip 显示完整数字。
5. `null` 数值渲染为 `—`（`text.muted`），不得渲染 `0`、`NaN` 或空字符串。

---

## 4. 间距与栅格

### 4.1 间距基准

- 基准单位 4px；网格步长 8 / 12 / 16 / 24 / 32。
- Terminal：面板内边距 12px，面板间距 8px，表格行高 28px，面板头高 32px，图表最小高度 260px，圆角 6px。
- Modern：卡片内边距 16px，卡片间距 16px，圆角 10px，卡片内分组间距 12px。
- 边框：始终 1px `border.subtle`，不使用 2px 以上实线描边做层级。

### 4.2 工作区栅格

- 主内容区 12 列；gutter 16px（Modern）/ 8px（Terminal）。
- 面板跨列建议：KPI 4 列、主图表 8 列、侧表 4 列；工作区拖拽布局的 `w/h` 以 12 列网格为单位（见 `API_SPEC.md` §3 Workspaces `layout_json`）。

### 4.3 断点行为表

| 断点 | 宽度 | Terminal 行为 | Modern 行为 |
|---|---|---|---|
| `sm` | ≥640px | 侧栏收为图标轨；表格允许横向滚动 | 单列卡片流 |
| `md` | ≥768px | 侧栏图标轨 + 浮层标签；双栏面板可拼接 | 两列卡片网格 |
| `lg` | ≥1024px | 侧栏展开文字导航；12 列工作区激活 | 两到三列卡片网格 |
| `xl` | ≥1280px | 多面板三栏（侧表 + 主图 + 指标） | 三列卡片网格，侧栏常驻 |
| `2xl` | ≥1536px | 内容最大宽度 1600px 居中，超出留 `bg.base` 边带 | 三列网格，卡片最大宽度 480px |

---

## 5. 组件规范

> 通用约定：`density?: 'terminal' | 'modern'`，缺省继承根节点 `data-density`。所有 props 中的时间戳为 ISO-8601 UTC 字符串，由 `formatTimestamp` 本地格式化。

### 5.1 Card

- **用途**：页面内信息分组容器，承载标题栏、主体、可选页脚。
- **结构**：`PanelHeader`（可选）→ 主体 `children` → 页脚 `footer`。
- **状态**：默认 / loading（内部骨架）/ unavailable（主体替换为 `UnavailableState`）。
- **Props**：

```ts
interface CardProps {
  title?: React.ReactNode
  status?: DataStatus
  provider?: string | null
  asOf?: string | null
  actions?: React.ReactNode
  footer?: React.ReactNode
  density?: Density
  className?: string
  children: React.ReactNode
}
```

- **Do**：头部固定展示状态徽章与时间戳；主体内容溢出时纵向滚动。
- **Don't**：卡片内再嵌同尺寸卡片；用 Card 做可点击整卡跳转（跳转走 `onRowClick` / `KpiTile`）。

### 5.2 PanelHeader

- **用途**：卡片/面板头部，左标题右操作区。
- **结构**：`title` + 可选 `subtitle` → `StatusBadge` + provider + asOf → 右侧 `actions`。
- **Props**：

```ts
interface PanelHeaderProps {
  title: string
  subtitle?: string
  badge?: DataStatus | React.ReactNode
  provider?: string | null
  asOf?: string | null
  actions?: React.ReactNode
  align?: 'left' | 'right'
}
```

- **Do**：操作按钮不超过 3 个，多余收进 `Select` 溢出菜单。
- **Don't**：头部放图表图例；省略 provider 导致来源不可追溯。

### 5.3 StatusBadge

- **用途**：数据状态唯一可视化入口；同时输出图标、文字、tooltip 与 `aria-label`。
- **结构**：徽章本体 + 紧随其后的 provider 文字 + asOf 时间（可选）。
- **Props**：

```ts
type DataStatus =
  | 'LIVE' | 'DELAYED' | 'EOD' | 'REFERENCE'
  | 'HISTORICAL' | 'SIMULATED' | 'UNAVAILABLE'

interface StatusBadgeProps {
  status: DataStatus | string | undefined
  provider?: string | null
  asOf?: string | null
  size?: 'sm' | 'md'
  className?: string
}
```

- **Do**：未识别状态按 `UNAVAILABLE` 兜底；tooltip 解释该状态的业务含义。
- **Don't**：只改背景色表达状态；在徽章里放价格数值。

### 5.4 DataTable

- **用途**：结构化报价、排名、矩阵明细；支持排序、行点击、行级状态徽章。
- **结构**：粘性表头 → 数据行 → 空态/骨架插槽。
- **Props**：

```ts
interface ColumnDef<T> {
  key: string
  header: React.ReactNode
  align?: 'left' | 'right' | 'center'
  numeric?: boolean
  width?: number | string
  sortable?: boolean
  render?: (row: T, index: number) => React.ReactNode
}

interface DataTableProps<T> {
  columns: ColumnDef<T>[]
  rows: T[]
  rowKey: (row: T) => string
  sort?: { key: string; dir: 'asc' | 'desc' }
  onSort?: (key: string, dir: 'asc' | 'desc') => void
  dense?: boolean
  stickyHeader?: boolean
  loading?: boolean
  empty?: React.ReactNode
  rowStatus?: (row: T) => DataStatus
  onRowClick?: (row: T) => void
}
```

- **Do**：数值列 `numeric: true` 自动右对齐 + 等宽字体；行 hover 用 `bg.panelAlt`。
- **Don't**：单元格塞图表（图表用 `Sparkline` 列）；省略行级状态导致混合状态表无法分辨。

### 5.5 Metric

- **用途**：面板内单项指标（ATR、RSI、置信度等），含标签、主值、涨跌与次级 delta。
- **Props**：

```ts
interface MetricProps {
  label: string
  value: number | string | null
  precision?: number
  unit?: string
  direction?: 'up' | 'down' | 'flat' | null
  delta?: number | null
  deltaPct?: number | null
  status?: DataStatus
  size?: 'sm' | 'md' | 'lg'
  hint?: string
}
```

- **Do**：`direction` 驱动箭头与颜色；`value === null` 渲染 `—`。
- **Don't**：delta 与主值共用一个颜色槽位；用 Metric 展示可跳转品种。

### 5.6 KpiTile

- **用途**：首屏品种概览卡片，展示价格、涨跌、迷你走势，点击进入图表页。
- **Props**：

```ts
interface KpiTileProps {
  symbol: string
  displayName?: string
  price: number | null
  change?: number | null
  changePct?: number | null
  status: DataStatus
  provider?: string | null
  asOf?: string | null
  sparkline?: number[] | null
  onClick?: () => void
}
```

- **Do**：主值 28px（Modern）/ 24px（Terminal）等宽；sparkline 颜色跟随 `direction`。
- **Don't**：tile 内嵌套按钮；缺行情时仍画空 sparkline。

### 5.7 ChartFrame

- **用途**：图表外层容器，统一头部状态、高度、加载/空/错误/不可用四种占位。
- **Props**：

```ts
interface ChartFrameProps {
  title: string
  status?: DataStatus
  provider?: string | null
  asOf?: string | null
  height?: number
  loading?: boolean
  empty?: React.ReactNode
  error?: string | null
  actions?: React.ReactNode
  children: React.ReactNode
}
```

- **Do**：最小高度 260px；占位态与图表同尺寸，避免布局跳动。
- **Don't**：图表组件自行渲染头部；在 error 态保留旧数据残影。

### 5.8 Toolbar

- **用途**：面板内控件行（周期、指标、方法、窗口等）。
- **Props**：

```ts
interface ToolbarProps {
  label?: string
  align?: 'start' | 'end' | 'between'
  wrap?: boolean
  children: React.ReactNode
}
```

- **Do**：控件间距 8px；分组之间用 16px 间距或竖分隔线。
- **Don't**：Toolbar 内混放正文段落。

### 5.9 Tabs

- **用途**：同级视图切换（周期、指标类型、方法选择）。
- **Props**：

```ts
interface TabsProps<T extends string> {
  tabs: {
    key: T
    label: string
    disabled?: boolean
    tooltip?: string
    count?: number
  }[]
  active: T
  onChange: (key: T) => void
  size?: 'sm' | 'md'
}
```

- **Do**：禁用 tab 保留可见并挂 tooltip 说明不支持原因；键盘 ←/→ 切换。
- **Don't**：用 Tabs 做跨页面导航；disabled 项直接隐藏。

### 5.10 Select

- **用途**：下拉单选（品种、指标、布局、工作区选择）。
- **Props**：

```ts
interface SelectProps {
  label?: string
  value: string
  options: { value: string; label: string; disabled?: boolean; hint?: string }[]
  onChange: (value: string) => void
  placeholder?: string
  disabled?: boolean
  error?: string
  ariaLabel?: string
  size?: 'sm' | 'md'
}
```

- **Do**：禁用项显示 `hint`（如"该品种暂不可用"）；键盘可搜索过滤。
- **Don't**：选项中放徽章以外的富文本。

### 5.11 SearchInput

- **用途**：全局品种搜索，带下拉建议与状态徽标。
- **Props**：

```ts
interface SearchInputProps {
  value: string
  onChange: (v: string) => void
  onSelect?: (symbol: string) => void
  options?: { symbol: string; displayName: string; status?: DataStatus }[]
  placeholder?: string
  disabled?: boolean
  shortcut?: string
}
```

- **Do**：匹配 symbol 与 displayName；建议项右侧显示状态徽章；`shortcut` 渲染键盘快捷键提示（如 `⌘K`）。
- **Don't**：未选中前触发跳转；忽略 `UNAVAILABLE` 品种（可显示但禁用选中）。

### 5.12 Toggle

- **用途**：布尔开关（指标显隐、布局密度、自动刷新）。
- **Props**：

```ts
interface ToggleProps {
  checked: boolean
  onChange: (v: boolean) => void
  label: string
  disabled?: boolean
  ariaLabel?: string
}
```

- **Do**：标签与开关同行；焦点环落在开关本体。
- **Don't**：用 Toggle 代替 Select 做三态以上选择。

### 5.13 Slider

- **用途**：连续数值调节（相关窗口、周期回看长度、排名条数）。
- **Props**：

```ts
interface SliderProps {
  label: string
  min: number
  max: number
  step?: number
  value: number
  onChange: (v: number) => void
  disabled?: boolean
  format?: (v: number) => string
}
```

- **Do**：右侧实时显示当前值；禁用态跟随数据源能力。
- **Don't**：步长 0；超出 API 允许区间（如窗口 10–500）。

### 5.14 Modal

- **用途**：删除确认、保存工作区、冲突解决等阻断性操作。
- **Props**：

```ts
interface ModalProps {
  open: boolean
  title: string
  description?: string
  children: React.ReactNode
  footer?: React.ReactNode
  onClose: () => void
  size?: 'sm' | 'md' | 'lg'
  confirmText?: string
  cancelText?: string
  onConfirm?: () => void
  danger?: boolean
}
```

- **Do**：`Esc` 关闭，焦点锁定在对话框内；`danger` 确认按钮用 down 色。
- **Don't**：Modal 内打开第二层 Modal；未确认即执行删除。

### 5.15 Toast

- **用途**：操作结果反馈（成功、失败、警告、信息），不打断当前视图。
- **Props**：

```ts
type ToastKind = 'success' | 'error' | 'warning' | 'info'

interface ToastItem {
  id: string
  kind: ToastKind
  title: string
  description?: string
  action?: { label: string; onClick: () => void }
}
```

- **Do**：默认 4s 自动消失，error 类停留 8s 并可手动关闭；右上角堆叠，最多 3 条。
- **Don't**：Toast 承载长错误堆栈；用 Toast 替代页面内 ErrorState。

### 5.16 EmptyState

- **用途**：列表/面板无数据（关注列表为空、无匹配搜索结果）。
- **Props**：

```ts
interface EmptyStateProps {
  title: string
  description?: string
  icon?: React.ReactNode
  actionLabel?: string
  onAction?: () => void
}
```

- **Do**：说明"为什么空"与下一步操作；图标用线性 lucide 风格。
- **Don't**：空态留纯白/纯黑区域无任何提示。

### 5.17 ErrorState

- **用途**：请求失败（4xx/5xx、网络错误）的面板级占位。
- **Props**：

```ts
interface ErrorStateProps {
  title?: string
  message: string
  code?: string
  detail?: Record<string, unknown>
  onRetry?: () => void
}
```

- **Do**：展示 API `error.code` 与人类可读 `message`；`onRetry` 重新发起请求。
- **Don't**：暴露内部堆栈；把 409 冲突当致命错误渲染。

### 5.18 Skeleton

- **用途**：加载中占位，按最终内容形态渲染骨架，避免布局跳动。
- **Props**：

```ts
interface SkeletonProps {
  variant?: 'text' | 'block' | 'row' | 'tile' | 'chart'
  rows?: number
  width?: number | string
  height?: number
  className?: string
}
```

- **Do**：骨架色 `bg.panelAlt`，1px 呼吸动画；表格骨架按 28px 行高铺行。
- **Don't**：骨架期展示旧数据并标注"加载中"；连续骨架超过 10s 提示可重试。

### 5.19 UnavailableState

- **用途**：数据源存在但当前不可用（缺凭证、上游停服、品种无报价），区别于"加载中"与"出错"。
- **Props**：

```ts
interface UnavailableStateProps {
  title?: string
  reason: string
  note?: string
  actionLabel?: string
  onAction?: () => void
}
```

- **Do**：引用 API `note`（如"FRED_API_KEY not configured"）；明确列出缺失凭证/限制。
- **Don't**：渲染猜测值或历史遗留值；用 unavailable 替代 empty。

### 5.20 SplitPane

- **用途**：工作区内左右/上下可拖拽分栏。
- **Props**：

```ts
interface SplitPaneProps {
  direction?: 'horizontal' | 'vertical'
  defaultRatio?: number
  minRatio?: number
  maxRatio?: number
  left: React.ReactNode
  right: React.ReactNode
  className?: string
}
```

- **Do**：拖拽手柄 8px 宽，hover 显示 accent 色；比例写入 `layout_json`。
- **Don't**：分栏内再套可独立保存的工作区面板。

### 5.21 Sparkline

- **用途**：KPI 与表格列内的迷你走势线，无坐标轴。
- **Props**：

```ts
interface SparklineProps {
  data: number[] | null
  width?: number
  height?: number
  direction?: 'up' | 'down' | 'flat'
  strokeWidth?: number
  ariaLabel?: string
}
```

- **Do**：无数据时返回空占位；线宽 1.5px。
- **Don't**：sparkline 加 tooltip 数值表（详细数据走主图表）。

---

## 6. 数据可视化规范

### 6.1 K 线图

- **涨跌色**：阳线（收 ≥ 开）实体 `up #16C784`，阴线 `down #EA3943`；影线与实体同色，1px。
- **十字光标**：纵线 + 横线均为 accent 色 40% 透明度虚线；光标 tooltip 显示 OHLC、成交量（`v=null` 时标注"无成交量"）、时间。
- **指标副图高度比**：主图 60%–65%；RSI 等振荡指标副图 20%；成交量副图 15%；多副图自上而下堆叠，各自独立 Y 轴刻度。
- **缺口**：周期不支持时整图进入 UnavailableState，不插值补蜡烛；聚合周期（`is_aggregated=true`）头部标注"由 1D 聚合"。
- **坐标**：价格轴在右侧，等宽字体；时间轴底部，日期格式随周期自适应。

### 6.2 热力图

- **色阶**：相关性用 §2.5 发散色阶；强弱排名可用同方向单色明度阶。
- **图例**：色阶条 + 刻度 -1.0 / -0.5 / 0 / 0.5 / 1.0；图例标题注明计算方法（pearson / spearman）与样本量。
- **缺值单元格**：灰色底 + 对角虚线 + `—`，不参与色阶插值；tooltip 写明不可用原因。
- **对角线**（自相关 r=1）用 `bg.panelAlt` 弱化，不染红/蓝。

### 6.3 排名条形（正负发散）

- 零轴居中：正向向右（`up`），负向向左（`down`）；条形末端标数值 2dp。
- 排名序号固定最左；置信度/样本量以次级文字附在数值下方。
- 条形最大宽度按当前列表最大值归一化，不跨面板硬编码像素。

### 6.4 多序列折线

- 序列颜色按 §2.4 分类序；图例可点击显隐，隐藏序列不重排颜色编号。
- **UNAVAILABLE 区间**：该段折线断开，两侧端点用灰色虚线各延伸一小段标记缺口，禁止跨缺口连线；缺口下方标注状态。
- 成交量为 `null` 时不绘制合成量柱，副图进入 UnavailableState。

### 6.5 图表空态与加载

- 加载：`Skeleton variant="chart"` 铺满 `ChartFrame`。
- 空（无蜡烛/无观测值）：`EmptyState` 说明样本不足。
- 错误：`ErrorState` 带重试；不可用：`UnavailableState` 带原因与凭证提示。
- 所有占位与图表同高，切换时面板高度不跳动。

---

## 7. 品牌与图标

### 7.1 文字标

- 主文字标：`FX INTELLIGENCE`，全大写，13px，字重 600，`text.primary`；副标 `Terminal V1.0`，11px，`text.muted`。
- 文字标旁放置抽象符号：**波形 + 网格**——三条竖向网格基线，叠加一条起伏正弦折线，折线使用 `accent.primary`，基线使用 `border.subtle`。

SVG 描述（24×24，stroke 1.5）：

```
viewBox 0 0 24 24
- 三条竖线 x=5,12,19，y1=4,y2=20，stroke=border.subtle
- 正弦路径 M2,14 C6,6 10,18 14,10 S20,6 22,12，fill=none，stroke=accent.primary，stroke-width=1.5
- 无填充块、无渐变、无紫色
```

### 7.2 图标规范

- 风格：lucide 线性图标，24×24 网格，stroke 1.5px，圆角端点；尺寸 16px（导航/按钮）/ 20px（面板操作）/ 24px（空态）。
- **禁止使用 emoji 作为功能图标**；状态徽章内的 `● ◐ ■ ◈ ▤ ✦ —` 为文字符号（text glyph），属于徽章语义的一部分，不计入 emoji。
- 导航图标与路由对应：Dashboard `grid`、强弱 `waves`、图表 `candlestick-chart`、相关性 `grid-2x2`、波动率 `activity`、宏观 `layers`、关注 `star`、工作区 `layout-dashboard`、系统 `settings`。

---

## 8. 可访问性

1. **对比度**：正文与背景对比度 ≥4.5:1；大字（≥18px 或 14px 加粗）≥3:1；`text.muted` 仅用于非关键时间戳与提示，不承载判断性信息。
2. **状态不只靠颜色**：见 §2.3，徽章必须有图标 + 文字；涨跌箭头 `▲/▼` 与数值方向同时呈现。
3. **键盘可达**：
   - Tab 顺序：导航 → 搜索 → 工具条 → 主内容 → 面板操作；所有交互元素可聚焦。
   - `Enter/Space` 激活按钮与行点击；`Esc` 关闭 Modal/Toast/下拉；`←/→` 切换 Tabs；`↑/↓` 在 Select 选项间移动。
   - 拖拽手柄可聚焦，`←/→` 调整分栏比例，`Enter` 吸附默认比例。
4. **Focus ring**：2px `accent.primary`，外偏移 2px；不使用 `outline: none` 而不补自定义环。
5. **ARIA**：徽章 `role="img"` + `aria-label`（如"数据状态：参考汇率"）；图表提供文本摘要（品种、周期、最新值、状态）；Toggle/Select 带可见标签或 `aria-label`。
6. **动效**：骨架呼吸动画与 hover 过渡均不超过 200ms；尊重系统"减弱动态效果"设置，关闭非必要动画。
