# QUANT_MODELS.md — 量化引擎模型说明

*负责人：A3 · 状态：已在 `backend/app/quant/` 下实现 · 冻结接口：A0*

本文档说明 `app.quant` 暴露的每一个量化模型：数学定义、输入/输出、参数、缺失值与异常值处理、年化规则、固定样本测试预期值，以及已知局限。所有函数均为**纯函数**：不联网、不访问数据库/文件系统、无全局可变状态（无缓存）。每个统计量只使用尾部数据：无居中窗口、无负向移位、不使用 `t` 之后的观测。

## 0. 约定

| 约定 | 定义 |
|---|---|
| 索引 | 带时区的 UTC `DatetimeIndex`，严格递增。朴素时间戳在格式化时按 UTC 处理。 |
| 收益帧 | **对数收益** `r_t = ln(P_t / P_{t-1})`，规范货币对方向（列 `EURUSD` = EUR/USD）。绝不直接对价格水平做相关。 |
| K 线帧 | 列为 `open, high, low, close`（float），可选 `volume`。 |
| 缺失值 | `NaN` 表示缺失；函数绝不对原始价格做前值填充或插值。指标预热期值直接丢弃，绝不填 0 或前值。 |
| 输出序列 | `[{"t": iso8601Z, "v": float}]`；分组指标（MACD、布林带）返回由这类序列组成的 dict。 |

公共接口（名称、参数与返回结构已冻结）：

`CURRENCIES`, `PAIR_SYMBOLS`, `compute_currency_strength`, `build_strength_rows`,
`compute_correlation`, `compute_rolling_correlation`, `compute_volatility`,
`compute_indicators`, `annualization_factor`.

---

## 1. 货币强弱模型（strength）

### 1.1 数学定义

对每个时点 `t`，每个报价货币对 `A/B` 贡献观测：

```
r(A/B)_t = S_A,t − S_B,t + ε_t
```

其中 `S_c,t` 是货币 `c` 在 `t` 时点的隐含货币强弱（strength）。识别约束为：

```
Σ_c S_c,t = 0
```

每个时点独立求解：在该时点可用的货币对上做加权最小二乘（WLS）：

```
min_S  Σ_i w_i · (r_i − (S_{b_i} − S_{q_i}))²      s.t.  Σ_c S_c = 0
```

权重 `w_i` 反映数据质量（参考价/收盘价 < 延迟行情 < 实时行情）；缺失权重默认 `1.0`。非正或非有限的权重被重置为 `1.0`。

**约束消除。** 消去本地锚定货币：`S_0 = −Σ_{j≥1} S_j`，因此约化后的设计矩阵行为 `A'[k, j] = A[k, j+1] − A[k, 0]`。加权系统通过最小范数最小二乘（`numpy.linalg.lstsq`）求解；得到的分量向量投影到零和超平面（`S ← S − mean(S)`），使 `ΣS = 0` 达到机器精度（每个已求解时点 `|ΣS| < 1e-9`）。

**连通分量。** 货币对在货币集合上构成图。只有挂接到锚定货币的连通分量可识别；其他分量中的货币（到锚定货币无观测路径）报为中性 `0.0`，而不是吸收 gauge 漂移。若锚定货币本身没有观测，则 BFS 从第一个出现的货币开始。

### 1.2 阈值

| 时点可用货币对数 | 行为 |
|---|---|
| `< 6` | 该时点不解算；整体 `quality = "INSUFFICIENT"`，强弱行为空/NaN。 |
| `6 … 11` | 已求解，`quality = "LOW"`。 |
| `≥ 12` | 已求解，`quality = "OK"`。 |

### 1.3 输入 / 输出

`compute_currency_strength(returns, weights=None)` →

| 字段 | 类型 | 含义 |
|---|---|---|
| `strengths` | `DataFrame` | 索引 = 时点，列 = 8 个 `CURRENCIES`；未求解时点为 NaN 行。 |
| `latest` | `dict[str, float]` | 最近一个已求解时点的强弱值。 |
| `constraint_sum` | `float` | 最近已求解时点的 `ΣS`；`abs < 1e-9`。 |
| `pairs_used` | `int` | 最近一次求解实际使用的货币对列数。 |
| `sample_size` | `int` | 已求解的时点数量。 |
| `quality` | `str` | `"OK" \| "LOW" \| "INSUFFICIENT"`。 |

`build_strength_rows(strengths, latest_extras=None)` → 行列表，字段为
`currency, strength, rank, change, confidence, sample_size, quality`：

* `rank`：1 = 最强（按强弱降序）。
* `change`：最新值减去上一个已求解时点；无上一行时为 `0.0`。
* `confidence` ∈ [0, 1]：货币对覆盖率 `min(1, pairs_used/28)`，再按质量折减
  （`OK` ×1.0，`LOW` ×0.7，`INSUFFICIENT` ×0.0）；`latest_extras` 中显式传入的
  `confidence` 覆盖该推导。
* `sample_size` / `quality`：提供时从 `latest_extras` 透传。

### 1.4 缺失值处理

* 某货币对在某时点收益为 `NaN`：仅跳过该时点的该货币对。
* 缺失的货币对列被忽略；求解使用当前存在的规范方向货币对。
* 低于 6 对下限的时点完全不解算（不做部分投影）。

### 1.5 固定样本与预期值

真实强弱（和为 0）：`EUR = +0.02, USD = −0.01, JPY = −0.01`，其余均为 `0`。
一致观测：

| 货币对 | 收益 | 恒等式 |
|---|---|---|
| EURUSD | 0.03 | S_EUR − S_USD |
| USDJPY | 0.00 | S_USD − S_JPY |
| EURJPY | 0.03 | S_EUR − S_JPY |
| EURGBP | 0.02 | 连接两个分量 |
| GBPCHF / GBPAUD / CHFAUD | 0.00 | 零值组边 |

预期：`S_EUR ≈ 0.02`，`S_USD ≈ −0.01`，`S_JPY ≈ −0.01`，其余货币 `0`
（绝对误差 `< 1e-9`），`ΣS = 0`。

**反向报价一致性。** 当 `EURJPY = 0.02`、`USDJPY = −0.01`（EURUSD 缺失）时，
隐含 EURUSD 收益为 `0.02 − (−0.01) = 0.03`；解出的 `S_EUR − S_USD` 符号
必须与该符号一致（EUR 强于 USD），不得反向。

### 1.6 已知局限

* **日频/参考数据**：ECB 式日频定盘没有盘中观测，因此 1h/4h 强弱不可识别；不得把日收盘价重采样为伪造的盘中收益。
* **定盘偏差**：参考汇率为日终定盘价；强弱反映定盘快照，而非实时银行间订单流。
* **分量 gauge**：与锚定货币断开的货币报为 `0`；不含锚定货币的分量没有绝对水平，只有内部相对排序。
* **三角噪声**：不一致报价（交叉汇率套利噪声）由 WLS 平均掉，而非被套利；某货币对权重过高会把拟合拉向该货币对。
* 强弱是相对 gauge，不是预期收益；不对前瞻期限内的方向作任何判断。

---

## 2. 相关性模型

### 2.1 数学定义

相关性基于**对数收益**计算，绝不使用价格水平。

* **Pearson（皮尔逊）**：

```
ρ(x, y) = Σ(x−x̄)(y−ȳ) / √(Σ(x−x̄)² · Σ(y−ȳ)²)
```

* **Spearman（斯皮尔曼）**：对每个序列取秩，并列值使用平均秩（`scipy.stats.rankdata`，
  `method="average"`），再对秩做 Pearson 相关。

观测在公共 UTC 索引上对齐（内连接），每个货币对使用**成对完整观测**
（pairwise-complete，各自独立剔除自身 NaN）。

### 2.2 参数与防护规则

| 参数 | 规则 |
|---|---|
| `window` | `[10, 500]` 内的整数；越界抛出 `ValueError`。 |
| `method` | `"pearson"` 或 `"spearman"`；其他值抛出 `ValueError`。 |
| 最小重叠 | 重叠观测 `< 30` 的货币对单元格为 `None`（不给出不可靠估计）。 |
| 常值序列 | 零方差序列相关系数无定义 → `None` 单元格。 |

### 2.3 输出

`compute_correlation(returns, window=100, method="pearson")` →

| 字段 | 含义 |
|---|---|
| `symbols` | 有序列名。 |
| `matrix` | `list[list[float | None]]`；对角线 = `1.0`。 |
| `window`, `method` | 回显参数。 |
| `sample_size` | 滚动窗口内所有所选符号均完整的行数。 |
| `as_of` | 最后一个滚动时点。 |
| `note` | `"computed on log returns, not prices"`。 |

`compute_rolling_correlation(a, b, window)` 在内连接索引上返回 Pearson 滚动相关
Series；预热期值为 `NaN`。

### 2.4 固定样本与预期值

| 样本 | 预期 |
|---|---|
| `y = 2x + 1`（60 个观测） | Pearson `= 1.0`（±1e-9）。 |
| `y = −3x + 2` | Pearson `= −1.0`（±1e-9）。 |
| 独立高斯对 | `|ρ| < 0.3`（固定随机种子样本）。 |
| `y = x³`，`x > 0` | Spearman `= 1.0`；Pearson `< 1 − 1e-6`。 |
| 仅 5 个重叠观测 | 单元格 `None`。 |
| 滚动窗口 10，40 个观测 | 长度 40；前 9 个 `NaN`，其余非 NaN。 |

### 2.5 已知局限

* 相关性基于窗口且非平稳；在压力/危机时段，原本分散化的资产一同抛售，相关性通常失效。
* Spearman 捕捉单调而非线性关联；它仍是秩统计量，不代表因果或协整。
* 短重叠被遮罩为 `None` 而非估计；矩阵全为 `None` 表示所选符号缺少对齐历史，不代表零相关。

---

## 3. 波动率模型

### 3.1 数学定义

**真实波幅（Wilder）：**

```
TR_t = max(H_t − L_t, |H_t − C_{t-1}|, |L_t − C_{t-1}|)
```

**ATR(14, Wilder)：** 首个 ATR 为前 14 个 TR 的均值；此后

```
ATR_t = (ATR_{t-1} · 13 + TR_t) / 14
```

`atr_pct = ATR / close · 100`。

**历史波动率（HV）：** 对数收益 `r_t = ln(C_t / C_{t-1})`，

```
HV_t = stdev(r_{t-w+1..t}, ddof=1) · √(annualization_factor)
```

**HV 百分位（percentile）：** 最新 HV 在该符号自身滚动 HV 历史中的百分位排名：
`100 · mean(history ≤ current)`。HV 观测少于 **60** 个 → `None`（绝不编造）。

**横截面 rank：** 1 = 所给符号中 HV 最低；并列取最低 rank。
`change` = 最新 HV 减去上一窗口 HV。

### 3.2 参数与防护规则

| 参数 / 规则 | 取值 |
|---|---|
| `window` | HV 滚动窗口（默认 20）。 |
| `timeframe` | 决定年化系数（见 §6）。 |
| 最少 K 线数 | `< 30` 根 K 线的符号整体省略。 |
| 无效价格 | 收盘价非正/非有限 → 省略该符号。 |
| HV 历史不足 | HV 点数 `< 60` 时 `hv_percentile = None`；上一窗口 HV 不可用时 `change = None`。 |

### 3.3 输出行字段

`symbol, atr, atr_pct, hv_annualized, hv_percentile, rank, change, window, sample_size, as_of`.

### 3.4 固定样本与预期值

* **常值价格**（H = L = C = 100）：`ATR = 0`，`atr_pct = 0`。
* **手算 ATR**：构造 `TR_t = t + 1`（`t = 0..29`，即 1…30），取
  `H = C + TR/2`，`L = C − TR/2`，`C = 10`。首个 ATR = `mean(1..14) = 7.5`；Wilder
  递推到第 30 根 K 线，最新 ATR ≈ `18.9859`（测试中对照独立手写 Wilder 循环断言，容差 1e-7）。
* **HV 年化**：最新 HV 必须等于 `stdev(最后一窗口对数收益, ddof=1) · √af`；
  已对 `timeframe="1h"`、`af = 252·24` 验证。
* **百分位边界**：30 根 K 线、窗口 20 → 仅 10 个 HV 点 → `hv_percentile = None`。
* **rank 排序**：平稳序列（σ=0.001）rank 为 1，波动剧烈序列（σ=0.02）rank 为 2。

### 3.5 已知局限

* HV 假设对数收益独立同分布；未对波动率聚集和状态切换建模。
* 60 点百分位下限在短历史上以响应性换取稳定性。
* ATR 以价格/pip 为单位；`atr_pct` 跨货币对归一化，但日元交叉盘的小数标度不同。

---

## 4. 技术指标

### 4.1 已实现指标

| 键 | 序列标签 | 定义 |
|---|---|---|
| `ema20/50/100/200` | 同标签 | EMA，`α = 2/(n+1)`；种子 = 前 `n` 个价格的 SMA；`EMA_t = α·EMA_{t-1} + (1−α)·C_t`。 |
| `sma20/50/200` | 同标签 | 算术滚动均值，`min_periods = n`。 |
| `rsi` | `rsi14` | RSI(14, Wilder)：Wilder 平滑平均涨幅/跌幅；`RS = avg_gain/avg_loss`；`RSI = 100 − 100/(1+RS)`。 |
| `macd` | `macd` 分组 | `MACD = EMA12 − EMA26`；`signal = EMA9(MACD)`（种子 = 前 9 个 MACD 值的 SMA）；`hist = MACD − signal`。 |
| `atr` | `atr14` | ATR(14, Wilder)，见 §3。 |
| `bb` | `bb20` 分组 | 中轨 = SMA20；`upper = middle + 2σ`，`lower = middle − 2σ`，σ = 滚动标准差（ddof=1）。 |

### 4.2 防护规则与边界情况

* 预热期值丢弃：EMA/SMA/ATR 序列在周期填满后才开始输出；不填 0，不前值结转。
* 未知指标键 → `ValueError`（上游映射为 HTTP 400 `VALIDATION_ERROR`）。
* 空帧、非有限或非正收盘价 → 所有请求序列返回空，并在顶层 `warnings` 列表中写入一条文本说明。
* RSI 边界：avg loss = 0 且 avg gain > 0 → `100`；avg gain = 0 → `0`；两者均为 0 → 50。
* 布林带 σ = 0（横盘）→ upper = middle = lower。

### 4.3 固定样本与预期值

* **EMA(3) 手算核对**，收盘价 `[10, 11, 12, 13, 14]`：种子 `EMA₂ = mean(10,11,12) = 11`；
  `EMA₃ = 0.5·11 + 0.5·13 = 12`；`EMA₄ = 0.5·12 + 0.5·14 = 13`。前两条为 NaN。
* **SMA(3) 手算核对**，收盘价 `1..10`：`SMA₃ = mean(1,2,3) = 2`，`SMA₄ = 3`，
  `SMA₅ = 4`；前两条为 NaN。
* **RSI**：单调上涨序列 → RSI = 100；单调下跌 → RSI = 0。
* **MACD**：每个 MACD 记录等于同一时点独立计算的 EMA12 − EMA26；
  每条记录 `hist = MACD − signal`。
* **布林带**：中轨序列逐条等于 SMA20 序列；σ > 0 时 upper > middle > lower。
* **ATR(14)**：最后一条记录与独立 Wilder 递推一致（见 §3.4）。

### 4.4 已知局限

* EMA 种子采用"前 `n` 个值 SMA"约定；以首根价格为种子的行情软件在早期 K 线上结果不同，但随时间收敛。
* 指标是价格衍生的趋势/均值回归辅助工具，不是交易信号；此处不应用任何阈值规则或回测。
* 所有指标滞后于最后一根 K 线；重绘只可能来自上游实时数据拼接，不来自本模块。

---

## 5. 无未来数据泄漏保证

每个估计量只读取截至 `t` 的观测：滚动窗口右对齐，RSI / ATR / Wilder 递推为因果递推，
强弱按时点逐个求解。测试套件包含显式泄漏检查：

* 强弱：在完整 30 期帧及其前 20 期上分别求解；公共 20 个时点的强弱一致到 1e-12。
* 指标：完整 60 根 K 线帧对比前 40 根；截至第 40 根的每条 EMA/RSI/ATR/MACD/BB 记录
  一致到 1e-12。

---

## 6. 年化系数

`annualization_factor(timeframe)`（未知 timeframe → 252）：

| 周期 | 系数 | 推导 |
|---|---|---|
| `1D` | 252 | 每年交易日数 |
| `1W` | 52 | 每年周数 |
| `1h` | 252 · 24 | 每小时 K 线 |
| `4h` | 252 · 6 | 四小时 K 线 |
| `30m` | 252 · 48 | 半小时 K 线 |
| `15m` | 252 · 96 | 一刻钟 K 线 |
| `5m` | 252 · 288 | 五分钟 K 线 |
| `1m` | 252 · 1440 | 一分钟 K 线 |

HV 年化值 = 对数收益滚动标准差 × √系数。

---

## 7. 测试清单（离线，pytest）

所有测试位于 `backend/tests/quant/`，运行命令：

```
cd backend && .venv/bin/python -m pytest tests/quant -q
```

| 分组 | 数量 | 覆盖内容 |
|---|---|---|
| 货币强弱 | 10 | 三分量解析解；逐时点 `ΣS = 0`；零收益 → 零；缺失货币对跳过；反向报价符号；货币对不足 `INSUFFICIENT`；6–11 对 `LOW`；权重拉动拟合；行构建器 rank/change/confidence；无未来数据泄漏。 |
| 相关性 | 9 | 完全 +1 / −1；独立 ≈ 0；成对缺失删除；Spearman 单调立方 = 1；重叠不足 `None`；滚动长度/预热期；窗口/方法校验；对数收益说明。 |
| 波动率 | 6 | 常值价格 ATR = 0；Wilder ATR 手算递推；HV 年化系数；百分位 <60 → None；横截面 rank；<30 根 K 线省略。 |
| 指标 | 9 | EMA 手算前值；SMA 手算值；RSI 100/0；MACD = EMA12 − EMA26 及 hist 恒等式；BB 中轨 = SMA20；ATR 手算递推；无未来数据泄漏；未知键抛错；空帧警告。 |

合计：**34 个测试**，全部离线通过。每个模型至少有一个固定样本测试
对照独立手算核对（而非"看起来单调"的弱断言）。

---

## 8. 跨模型已知局限（汇总）

1. **频率错配**：没有真实盘中观测时，日频参考数据无法支撑盘中强弱/波动率。
2. **状态依赖**：相关性与 HV 向后看，在危机中失稳；它们是描述性指标，不是预测。
3. **gauge 自由度**：强弱的零点任意；只有连通分量内部的相对差异可识别。
4. **数据源偏差**：参考定盘汇率携带定盘快照的偏差与时间点。
5. **平稳性假设**：HV 与 Pearson 相关假设收益分布稳定；未对波动率聚集、肥尾和结构突变建模。
