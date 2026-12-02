# 设计令牌（Design Tokens，由 A0 冻结）

A6 将其展开为 `DESIGN_SYSTEM.md`；A5 在 Tailwind 配置 + CSS 变量中逐字实现。不得另造第二套配色。

## 颜色 —— Professional Terminal（深色，默认）

| 令牌 | Hex | 用途 |
|---|---|---|
| `bg.base` | `#0B0E11` | 应用背景 |
| `bg.panel` | `#12161B` | 面板 / 卡片 |
| `bg.panelAlt` | `#171C22` | 表头、悬停行 |
| `border.subtle` | `#232A33` | 1px 分隔线 |
| `text.primary` | `#E6EAF0` | 数值 |
| `text.secondary` | `#9AA5B4` | 标签 |
| `text.muted` | `#66707E` | 时间戳、提示 |
| `accent.primary` | `#38BDF8` | 焦点、链接、选中态 |
| `accent.warm` | `#F5A524` | 注意 / 陈旧数据 |
| `semantic.up` | `#16C784` | 仅用于上涨 |
| `semantic.down` | `#EA3943` | 仅用于下跌 |
| `semantic.warn` | `#F5A524` | 警告、REFERENCE 徽章 |
| `semantic.info` | `#38BDF8` | 信息类徽章 |
| `semantic.unavailable` | `#6B7280` | UNAVAILABLE、禁用态 |

## 颜色 —— Modern Dashboard（浅色）

`bg.base #F6F7F9`、`bg.panel #FFFFFF`、`border.subtle #E3E7ED`、`text.primary #0F172A`、
`text.secondary #5B6675`、`accent.primary #0EA5E9`，涨跌/警告/不可用语义色保持一致。

## 状态徽章映射（须同时含文字 + 图标，仅靠颜色不足）

`LIVE` 绿色描边 · `DELAYED` 琥珀色 · `EOD` 石板色 · `REFERENCE` 琥珀色描边 ·
`HISTORICAL` 石板色 · `SIMULATED` 品红 `#C084FC` 并配横幅 · `UNAVAILABLE` 灰色、虚线边框。

## 排版

* UI: `-apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`
* 数字: `"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace`，`font-variant-numeric: tabular-nums`
* 字号阶梯：11px 微型标签（大写，字距 .04em）· 12px 表格 · 13px 正文 · 15px 章节标题 · 20px 页面标题 · 28px KPI 数值

## 几何 / 密度

* 4px 间距基准；8/12/16/24 栅格步长。
* 圆角：终端 6px，现代 10px。边框恒为 1px `border.subtle`。
* 终端：表格行高 28px，面板头 32px，图表最小高度 260px。
* 现代：卡片内边距 16px，间距 16px，KPI 数值 28px。
* 断点：`sm 640`、`md 768`、`lg 1024`、`xl 1280`、`2xl 1536`。工作区网格 = 12 列。

## 规则

1. 绿/红仅用于涨跌方向，绝不做装饰。
2. 每个数字按其单位/精度规则显示（FX 5dp，JPY 对 3dp；指数 2dp）。
3. 每个 widget 头部展示：标题 + 状态徽章 + provider + 截止时间。
4. 不使用紫/靛蓝品牌配色（已明确否决）。
