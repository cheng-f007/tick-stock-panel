# abu 四大类"交织策略" → Tick Stock Panel (TSP) 近似重建清单

> ## 重要前提（务必先读）
>
> 1. 本文所述 4 大类"交织策略"（图形交织图形 / 均线交织图形 / K线交织图形 / 均线交织K线）在 **abu 开源仓库（GitHub `bbfamily/abu`）中没有任何源码**，它们仅是 `abuquant.com` 网站展示页上的**组合策略**展示条目。
> 2. 这些交织策略的**核心算法——缠论、谐波理论、波浪理论、形态识别模型均未开源**，官方只展示"某技术信号 ✚ 某模型"的组合打分结果，不公开判定函数、阈值与权重。
> 3. 本次是**用基础技术组件（均线 MA / 趋势线近似 / HHV-LLV / K线 OHLC 形态）近似重建**，属于**近似复现，不是原版复现**。所有策略的判定口径、参数阈值、组合逻辑都与原版存在差异，差异与局限见第四节。
> 4. 所有命中行仅为**技术信号标记**，不含成交价、滑点、收益等任何臆造回测数据；不构成投资建议。

- 原始清单来源：`bbfamily/abu` GitHub `readme.md` 中"📡 图形信号 交织…"四节（对应 `abuquant.com/find_itl_v3.html`、`find_ma_adv_v3.html`、`find_kc_v3.html`、`find_kc_ma_v3.html`，站内有人机验证无法直接抓取，故以官方 readme 为准）。
- 目标项目：`G:/tick-stock-panel/`（Python + Polars），策略落地目录 `data/strategies/custom/`，前缀按类细分：`abu_itl_` / `abu_ma_` / `abu_kc_` / `abu_kcma_`。
- 未改引擎源码，未 commit/push，未臆造任何回测收益数据。

---

## 一、转译总览

| 项目 | 说明 |
|---|---|
| 原始交织子策略 | 官方 readme 四节共 **57 个条目**（图形交织 27 / 均线交织图形 10 / K线交织图形 10 / 均线交织K线 10）；其中图形交织节第 14 与 18 完全重复、第 4 与 12 链接相同，去重后约 55 个；团队交付口径称"53 个"（口径差异见下） |
| 本次近似重建 | **21 个**（每类挑基础组件可近似者：图形 5 / 均线图形 6 / K线图形 6 / 均线K线 4） |
| 未重建 | 其余约 32~36 个：依赖缠论买卖点/中枢、谐波（蝙蝠/伽利/螃蟹/赛福/蝴蝶）、波浪理论浪型计数、形态模型Matcher 等**未开源核心算法**，无法用基础组件等价重建 |
| 执行后端 | 全部 `python_history_legacy`，`LOOKBACK_DAYS=120`，`timeframes=["1d"]`，`asset_types=["stock"]`，`REQUIRED_FEATURES=set()` |
| 卖出信号 | 4 个（葛兰威尔⑥ / 断头铡刀 / 倾盆大雨 / 毒蜘蛛）输出为 **退出命中行**（`EXIT_SIGNALS`），`tags` 含"卖出信号" |

> 关于"53"口径：团队任务书称"53 个原始子策略"。官方 readme 实际列示 57 条（含 1 组完全重复 14/18、1 组同链接不同名 4/12）。本清单**完整保留官方 57 条逐条标注**，并注明重复项，便于核对；"53"可理解为去重/剔除重复条目后的约数，不影响"21 项已近似重建"的结论。

---

## 二、4 大类原始子策略完整清单（逐条标注重建状态）

状态说明：
- **已近似重建** → 给出对应 TSP 策略文件（基础组件近似，非原版）。
- **未重建-未开源** → 依赖缠论/谐波/波浪/形态识别等未开源核心算法，无法等价重建。

### A 类：图形信号 交织 图形信号（`find_itl_v3.html`，27 条）

| # | 原始子策略（交织组合） | 重建状态 | TSP 文件 |
|---|---|---|---|
| 1 | 📐 上升三角整理向上突破 ✚缠论/谐波/趋势线/波浪/形态 | 已近似重建 | `abu_itl_triangle_up_v01.py` |
| 2 | 🌊 波浪理论回调浪c点 ✚… | 未重建-未开源 | — |
| 3 | ✂️ 升趋势向下破位风险 ✚… | 已近似重建 | `abu_itl_trend_break_risk_v01.py` |
| 4 | 🐶 c点将上涨到d点完成降赛福 ✚… | 未重建-未开源 | — |
| 5 | ☯ 缠论中继❸买向上 ✚… | 未重建-未开源 | — |
| 6 | 🚩 降楔型整理向上突破 ✚… | 已近似重建 | `abu_itl_wedge_dn_break_v01.py` |
| 7 | 🦇 蝙蝠到达升蝙蝠d点 ✚… | 未重建-未开源 | — |
| 8 | ☯️ 缠论中继❷买向上 ✚… | 未重建-未开源 | — |
| 9 | 🌊 波浪理论回调浪反转 ✚… | 未重建-未开源 | — |
| 10 | ⚔️ 趋势线突破机会 ✚… | 已近似重建 | `abu_itl_trendline_break_v01.py` |
| 11 | ☯️ 缠论中继❸卖向下 ✚… | 未重建-未开源 | — |
| 12 | 🐶 降赛福d点完成 ✚…（与#4同链接） | 未重建-未开源 | — |
| 13 | ▴▲▴ 头肩顶向下突破 ✚… | 未重建-未开源 | — |
| 14 | ✂️ 升趋势强支撑破位可能 ✚… | 未重建-未开源 | — |
| 15 | 🌊 上涨回调浪中继b ✚… | 未重建-未开源 | — |
| 16 | 🦊 降伽利d点完成 ✚… | 未重建-未开源 | — |
| 17 | ☯️ 缠论中继❷卖向下 ✚… | 未重建-未开源 | — |
| 18 | ✂️ 升趋势强支撑破位可能 ✚…（与#14完全重复） | 未重建-未开源 | — |
| 19 | ❐ 下跌矩形达成下跌目标 ✚… | 已近似重建 | `abu_itl_rect_dn_target_v01.py` |
| 20 | 🌊 波浪理论下跌中继c ✚… | 未重建-未开源 | — |
| 21 | 🦀️ 升螃蟹d点完成 ✚… | 未重建-未开源 | — |
| 22 | ⚑ 降旗形整理向上突破 ✚… | 未重建-未开源 | — |
| 23 | ☯ 缠论反转❶买向上 ✚… | 未重建-未开源 | — |
| 24 | 🌊 波浪理论上涨中继c ✚… | 未重建-未开源 | — |
| 25 | 🦇 升蝙蝠第3反弹目标 ✚… | 未重建-未开源 | — |
| 26 | 🚩 升楔型达成整理下跌目标 ✚… | 未重建-未开源 | — |
| 27 | ☯ 缠论中枢b刚完成 ✚… | 未重建-未开源 | — |

A 类小计：27 条中已近似重建 5 条，未重建 22 条。

### B 类：均线信号 交织 图形信号（`find_ma_adv_v3.html`，10 条）

| # | 原始子策略（交织组合） | 重建状态 | TSP 文件 |
|---|---|---|---|
| 1 | 【金蜘蛛】买入点 ✚📐形态反转中继 | 已近似重建 | `abu_ma_golden_spider_v01.py` |
| 2 | 葛兰威尔第①买入点 ✚🌊波浪理论 | 已近似重建 | `abu_ma_grenville_b1_v01.py` |
| 3 | 【金银山谷】买入点 ✚☯️缠论 | 未重建-未开源 | — |
| 4 | 葛兰威尔第⑥卖出点 ✚📡谐波理论 | 已近似重建（卖出） | `abu_ma_grenville_s6_v01.py` |
| 5 | 【战机起航】卖出点 ✚📈趋势线理论 | 未重建-未开源 | — |
| 6 | 葛兰威尔第③买入点 ✚☯️缠论 | 已近似重建 | `abu_ma_grenville_b3_v01.py` |
| 7 | 【乌云密布】卖出点 ✚🌊波浪理论 | 未重建-未开源 | — |
| 8 | 【旱地拔葱】买入点 ✚📐形态反转中继 | 已近似重建 | `abu_ma_dry_up_jump_v01.py` |
| 9 | 葛兰威尔第⑦卖出点 ✚📈趋势线理论 | 未重建-未开源 | — |
| 10 | 【断头铡刀】卖出点 ✚📡谐波理论 | 已近似重建（卖出） | `abu_ma_chopper_v01.py` |

B 类小计：10 条中已近似重建 6 条，未重建 4 条。

### C 类：K线信号 交织 图形信号（`find_kc_v3.html`，10 条）

| # | 原始子策略（交织组合） | 重建状态 | TSP 文件 |
|---|---|---|---|
| 1 | 多方尖兵 ✚波浪/形态/谐波/缠论/趋势线 | 已近似重建 | `abu_kc_up_pioneer_v01.py` |
| 2 | 高开跳空缺口 ✚… | 已近似重建 | `abu_kc_up_jump_gap_v01.py` |
| 3 | 塔形底\|圆底 ✚… | 已近似重建 | `abu_kc_up_tower_v01.py` |
| 4 | 冉冉上升\|稳步上涨 ✚… | 未重建-未开源 | — |
| 5 | 降势受阻 ✚… | 未重建-未开源 | — |
| 6 | 上涨Pinbar组合 ✚… | 已近似重建 | `abu_kc_up_pinbar_v01.py` |
| 7 | 倾盆大雨 ✚… | 已近似重建（卖出） | `abu_kc_dn_down_pour_v01.py` |
| 8 | 低档五阳线 ✚… | 未重建-未开源 | — |
| 9 | 上涨身怀六甲 ✚… | 未重建-未开源 | — |
| 10 | 双针探底 ✚… | 已近似重建 | `abu_kc_up_2needle_v01.py` |

C 类小计：10 条中已近似重建 6 条，未重建 4 条。

### D 类：均线信号 交织 K线信号（`find_kc_ma_v3.html`，10 条）

| # | 原始子策略（交织组合） | 重建状态 | TSP 文件 |
|---|---|---|---|
| 1 | 葛兰威尔第②买入点 ✚5根K线信号 | 已近似重建 | `abu_kcma_grenville_b2_v01.py` |
| 2 | 【毒蜘蛛】卖出点 ✚4根K线信号 | 已近似重建（卖出） | `abu_kcma_poison_spider_v01.py` |
| 3 | 【鱼跃龙门】买入点 ✚3根K线信号 | 已近似重建 | `abu_kcma_fish_gate_v01.py` |
| 4 | 【死亡谷】卖出点 ✚2根K线信号 | 未重建-未开源 | — |
| 5 | 【高山滑雪】买入点 ✚1根K线信号 | 已近似重建 | `abu_kcma_alpine_skiing_v01.py` |
| 6 | 葛兰威尔第④买入点 ✚5根K线信号 | 未重建-未开源 | — |
| 7 | 【烘云托月】买入点 ✚4根K线信号 | 未重建-未开源 | — |
| 8 | 【绝命跳】卖出点 ✚3根K线信号 | 未重建-未开源 | — |
| 9 | 葛兰威尔第③买入点 ✚2根K线信号 | 未重建-未开源 | — |
| 10 | 【蛟龙出海】买入点 ✚1根K线信号 | 未重建-未开源 | — |

D 类小计：10 条中已近似重建 4 条，未重建 6 条。

**合计：已近似重建 21 条，未重建 36 条（含 A 类重复条目），官方列示 57 条。**

---

## 三、21 个重建策略的公式说明

统一 Polars 口径（全部已通过引擎 AST 安全校验）：

- `MA(N)` = `close.rolling_mean(window_size=N).over("symbol")`
- `HHV(N)/LLV(N)` = `high.rolling_max/low.rolling_min(window_size=N).over("symbol")`
- `shift/cross` 均带 `.over("symbol")`；`rolling_*` 用关键字 `window_size=`
- 涨幅 = `close/close.shift(1).over("symbol") - 1`；振幅 = `(high-low)/close`
- 无 `getattr/setattr/eval/exec/__import__/open` 等内省/危险函数

### A 类 图形交织图形（itl_）

| 策略 | 近似公式（命中条件，全部 over symbol） | 原版差异 |
|---|---|---|
| `abu_itl_triangle_up_v01` | `abs(HHV20-HHV10)/HHV10<2%` 且 `LLV10>LLV10.shift(10)` 且 `C>HHV20.shift(1)` 且 `V>MA(V,5)*1.2` | 只近似"高点走平+低点抬高"，无缠论/谐波共振打分 |
| `abu_itl_wedge_dn_break_v01` | `amp10 < amp10.shift(10)`（日均振幅收敛）且 `C>HHV10.shift(1)` | 未拟合楔形上下两条趋势线，仅用振幅收敛近似 |
| `abu_itl_trendline_break_v01` | `C>MA20` 且 `MA20>MA20.shift(5)` 且 `C>HHV20.shift(1)` | 用 MA20 斜率代替真实趋势线两点拟合 |
| `abu_itl_trend_break_risk_v01` | `MA20>MA60` 且 `C<MA20` 且 `C<LLV10.shift(1)` | 破位风险标记，非买入；未结合缠论中枢破位判定 |
| `abu_itl_rect_dn_target_v01` | `(HHV20-LLV20)/LLV20<8%`（箱体）且 `C<LLV20.shift(1)` | 矩形目标达成标记，未用波浪/形态目标位测算 |

### B 类 均线交织图形（ma_）

| 策略 | 近似公式 | 原版差异 |
|---|---|---|
| `abu_ma_golden_spider_v01` | `(max(MA5,10,20,30,60)-min(...))/C<3%` 且 `MA5>MA10>MA20` 且 `C>MA60` 且 `V>MA(V,5)*1.2` | 粘合阈值人为设定；无形态反转中继模型 |
| `abu_ma_grenville_b1_v01` | `C.shift(1)<=MA20.shift(1)` 且 `C>MA20` 且 `MA20>=MA20.shift(3)` | 无波浪理论共振过滤 |
| `abu_ma_grenville_b3_v01` | `C>MA20` 且 `L<=MA20` 且 `C>O` 且 `MA20>MA20.shift(3)` | 无缠论共振过滤 |
| `abu_ma_grenville_s6_v01`（卖出） | `C.shift(1)>=MA20.shift(1)` 且 `C<MA20` 且 `MA20<=MA20.shift(3)` → EXIT | 无谐波共振；输出退出命中行 |
| `abu_ma_dry_up_jump_v01` | 涨幅`>5%` 且 `V>MA(V,5)*2` 且 `C.shift(1)<=MA20.shift(1) 且 C>MA20` | 放量倍数/涨幅阈值为约定值；无形态模型 |
| `abu_ma_chopper_v01`（卖出） | 跌幅`>5%` 且同时 `C.shift(1)>=MA5/10/20.shift(1) 且 C<MA5/10/20` → EXIT | 无谐波共振；输出退出命中行 |

### C 类 K线交织图形（kc_）

| 策略 | 近似公式 | 原版差异 |
|---|---|---|
| `abu_kc_up_pioneer_v01` | t-4 长阳涨幅`>3%` 且 t-3~t-1 三日小实体`abs(C-O)/C<1.5%` 且 `C>max(H.shift(1..3))` | 尖兵形态 offset 为约定；无波浪/缠论/谐波组合 |
| `abu_kc_up_jump_gap_v01` | `O>H.shift(1)*1.01` 且 `C>O` | 缺口判定阈值为约定；无多模型共振 |
| `abu_kc_up_tower_v01` | t-8→t-3 跌`>3%` 且 t-3~t-1 振幅`<2%` 且 `C>O 且 C>C.shift(1)` | 塔形/圆底形态仅近似；无模型共振 |
| `abu_kc_up_pinbar_v01` | 下影线`min(O,C)-L > 2*实体` 且 `abs(C-O)/C<1.5%` 且 `C>O` 且 `(H-C)/C<1%` | 单 K 形态近似；无多模型共振 |
| `abu_kc_dn_down_pour_v01`（卖出） | `O>C.shift(1)` 且 `C<O.shift(1)` 且 跌幅`>2%` → EXIT | 双 K 形态近似；输出退出命中行 |
| `abu_kc_up_2needle_v01` | 连续 2 日下影线`>2*实体` 且 `abs(L-L.shift(1))/L.shift(1)<2%` | 无缠论/波浪共振打分 |

### D 类 均线交织K线（kcma_）

| 策略 | 近似公式 | 原版差异 |
|---|---|---|
| `abu_kcma_fish_gate_v01` | `MA5.shift(1)<=MA20.shift(1)` 且 `MA5>MA20`（上穿）且 涨幅`>3%` | 原版为均线交织 3 根 K 线信号，未开源；此处仅金叉+涨幅 |
| `abu_kcma_poison_spider_v01`（卖出） | `MA5.shift(1)>=MA20.shift(1)` 且 `MA5<MA20`（下穿）且 跌幅`>3%` → EXIT | 原版 4 根 K 线信号未开源；输出退出命中行 |
| `abu_kcma_grenville_b2_v01` | `C>MA20` 且 `L<=MA20` 且 `C>O` 且 `MA20>MA20.shift(3)` | 原版 5 根 K 线信号未开源；此处用回踩获支撑近似 |
| `abu_kcma_alpine_skiing_v01` | `MA5>MA10>MA20` 且连续 3 日（`C>O` 且 涨幅`<3%`） | 原版 1 根 K 线信号未开源；此处用多头排列+连续小阳近似 |

---

## 四、口径差异与局限（必读）

1. **非原版复现**：abu 交织策略是"基础技术信号 ✚ 缠论/谐波/波浪/形态模型"的二阶组合打分（`find_itl_v3` 等页面展示"综合量化分数"与看多/看空信号），核心模型与权重未开源。本次只取其中**可用 OHLCV 表达的基础信号部分**做近似，缺失所有模型共振项。
2. **无组合打分**：原版是二阶交织（两个信号叠加并按模型打分），本重建为**单条件布尔过滤**，不产出综合分数、不输出看多/看空强度。
3. **阈值人为约定**：走平/粘合/放量/跳空/振幅等阈值（2%/3%/1.2 倍等）为基础组件常用值，非原版标定值。
4. **形态 offset 近似**：多方尖兵、塔形底等形态的 K 线根数/位置为近似约定，与原版形态 Matcher 的识别逻辑不同。
5. **趋势线/楔形**：用 MA 斜率与振幅收敛代替真实趋势线拟合，几何意义不同。
6. **卖出信号语义**：葛兰威尔⑥、断头铡刀、倾盆大雨、毒蜘蛛输出为**退出命中行**（`EXIT_SIGNALS`），非买入；原版还需与模型共振确认，此处无。
7. **无订单/持仓状态**：TSP 引擎在 `as_of` 日过滤展示命中行，不模拟次日成交、滑点、成本、收益。
8. **窗口预热**：满窗 `rolling_mean/max/min`，前 N 日由 null 自然剔除；与原版全历史口径不同。

---

## 五、自检结果（后端干净环境）

环境：`cd G:/tick-stock-panel/backend && PYTHONPATH= .venv/Scripts/python.exe`（Polars 1.44.1）

方法：① `importlib` 逐个加载 21 个文件并在 **3 股 × 200 日**模拟 DF 上调 `filter_history(df, 默认参数)`；② 再用 `StrategyEngine._load_file()` 做引擎 AST 安全校验 + 模块加载。

| # | 策略 | importlib+filter | 引擎加载 | 默认命中行(模拟) |
|---|---|---|---|---|
| 1 | abu_itl_triangle_up_v01 | PASS | PASS | 8 |
| 2 | abu_itl_wedge_dn_break_v01 | PASS | PASS | 23 |
| 3 | abu_itl_trendline_break_v01 | PASS | PASS | 20 |
| 4 | abu_itl_trend_break_risk_v01 | PASS | PASS | 15 |
| 5 | abu_itl_rect_dn_target_v01 | PASS | PASS | 0 |
| 6 | abu_ma_golden_spider_v01 | PASS | PASS | 7 |
| 7 | abu_ma_grenville_b1_v01 | PASS | PASS | 9 |
| 8 | abu_ma_grenville_b3_v01 | PASS | PASS | 15 |
| 9 | abu_ma_grenville_s6_v01 | PASS | PASS | 13 |
| 10 | abu_ma_dry_up_jump_v01 | PASS | PASS | 0 |
| 11 | abu_ma_chopper_v01 | PASS | PASS | 0 |
| 12 | abu_kc_up_pioneer_v01 | PASS | PASS | 1 |
| 13 | abu_kc_up_jump_gap_v01 | PASS | PASS | 31 |
| 14 | abu_kc_up_tower_v01 | PASS | PASS | 0 |
| 15 | abu_kc_up_pinbar_v01 | PASS | PASS | 76 |
| 16 | abu_kc_dn_down_pour_v01 | PASS | PASS | 0 |
| 17 | abu_kc_up_2needle_v01 | PASS | PASS | 38 |
| 18 | abu_kcma_fish_gate_v01 | PASS | PASS | 5 |
| 19 | abu_kcma_poison_spider_v01 | PASS | PASS | 3 |
| 20 | abu_kcma_grenville_b2_v01 | PASS | PASS | 15 |
| 21 | abu_kcma_alpine_skiing_v01 | PASS | PASS | 12 |

**汇总：21/21 PASS。** 5 个默认 0 命中的策略仅因平滑随机模拟数据缺少对应严苛形态，布尔过滤逻辑正常、引擎加载无误，非报错。放宽阈值后 5 个均可正常触发，证明逻辑可用：

| 策略 | 放宽参数 | 命中行 |
|---|---|---|
| abu_itl_rect_dn_target_v01 | box_pct=20% | 7 |
| abu_ma_dry_up_jump_v01 | pct_min=2%, vol_mult=1.0 | 15 |
| abu_ma_chopper_v01 | pct_min=2% | 10 |
| abu_kc_up_tower_v01 | drop_pct=1%, amp_pct=5% | 13 |
| abu_kc_dn_down_pour_v01 | drop_pct=0.5% | 16 |

**引擎/API 验证**：重启后端（`uvicorn app.main:app --host 127.0.0.1 --port 3019`）后，`GET /api/strategies` 返回策略总数 **76**（原 55 + 新 21），`load_errors=0`，21 个新 id 全部在位。

---

## 六、风险提示

- 风险提示：个人研究用技术标记，不构成投资建议；历史表现不代表未来收益。
- 本清单是**近似重建**，不是 abu 原版交织策略的复现；原版核心算法（缠论/谐波/波浪/形态识别）未开源，无法等价实现，请勿将近似信号等同于原版信号。
- 卖出/风控类策略输出"退出命中行"，非买入信号，单独运行仅供风控标注，需与买入策略配合。
- 所有命中行均为技术信号标记，TSP 引擎按 `as_of` 日过滤展示；不含成交价、滑点、收益等臆造回测数据。
