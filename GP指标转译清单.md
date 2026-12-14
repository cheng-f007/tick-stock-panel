# GP 指标转译清单（通达信 TXT → Tick Stock Panel 图表指标）

- 产物 JSON：`G:/tick-stock-panel/data/indicators_gp_converted.json`
- 包格式：`DefinitionsPackage`（`format=tick-chart-indicators`, `version=1`），共 10 个定义
- 验收：10/10 通过 `ChartIndicator` 模型校验、`compile_indicator()` 与 `DefinitionsPackage.model_validate_json()`

## 一、逐文件转译结果

| 源文件 | TSP ID | 名称 | pane/format | 编译 | 状态 | 关键改动 | 口径差异说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GS主升选股_v0.2.txt | `gp_gs_main_rise` | GS主升选股（主图） | main/price | PASS | 成功（等价改写） | 15层递归的买/卖赋值内联进IF，语句数降至80以内；绘图与输出线全保留 | 无数值口径差异；仅减少中间变量条数，逐层语义不变 |
| 捉妖_主力捉妖_v0.2.txt | `gp_zhuoyao_main` | 捉妖·主力捉妖（主图） | main/price | PASS | 成功（等价改写） | CAPITAL→TURNOVER_RATE*10；清理注释内嵌套花括号修复括号解析 | 资金强度改用换手率口径，数学等价；图标/文字/通道/K线重绘不变 |
| 顶底风向标_启动K_v0.2.txt | `gp_dingdi_startk` | 顶底风向标·启动K（主图） | main/price | PASS | 成功（降级） | DRAWICON 图标号 3→1 | 仅图标样式降级，埋点位置与信号条件不变 |
| 分时主图_v0.2.txt | `gp_minute_main` | 分时主图·终极优化（分钟） | main/price | PASS | 成功（降级） | 删除 DATETODAY/JY/FS前收1~9；DYNAINFO(3/5/6)→PREV_CLOSE、HHV(H,0)、LLV(L,0)；图标45→1/2；reset_daily | 多周期前收引用整体删除（原文算而未用）；昨收/当日高低改用已接入字段，分时口径近似 |
| 捉妖_资金动能_v0.2.txt | `gp_zhuoyao_fund_mom` | 捉妖·资金动能（副图） | sub/number | PASS | 成功（降级） | CAPITAL→TURNOVER_RATE*10；删除2条 DRAWLINE 未来函数 | 资金强度数学等价；趋势连线不再绘制，由资金动能/均势数值线承担 |
| 捉妖_趋势共振_v0.2.txt | `gp_zhuoyao_trend_res` | 捉妖·趋势共振（副图） | sub/number | PASS | 成功 | 原文件已可编译，仅追加转译说明注释 | 无改动 |
| GS_机构活跃度_v0.1.txt | `gp_gs_institution` | GS·机构活跃度（副图） | sub/number | PASS | 成功 | 原文件已可编译，仅追加转译说明注释 | 无改动；品种过滤由 universe 池限定 |
| 多维起爆选股_v0.2.txt | `gp_duowei_qibao` | 多维起爆选股（信号） | sub/number | PASS | 成功（降级） | 删除 INDEXC 大盘跌幅过滤条件 | 逆势买点放宽：不再要求大盘跌超1.5%，仅保留个股条件，假信号可能增多 |
| 捉妖_三指共振选股_v0.2.txt | `gp_three_finger_xuan` | 捉妖·三指共振选股（信号） | sub/number | PASS | 成功（等价改写） | 两处 CAPITAL→TURNOVER_RATE*10 | 资金强度数学等价；严格档/容错档逻辑不变 |
| 捉妖_双信号共振选股_v0.2.txt | `gp_double_signal_xuan` | 捉妖·双信号共振选股（信号） | sub/number | PASS | 成功（等价改写） | 两处 CAPITAL→TURNOVER_RATE*10 | 资金强度数学等价；双信号判据不变 |

## 二、编译明细（PASS 验证）

| ID | 有效语句 | 数值输出 | 绘图语句 | 依赖字段 | 源码字符 | 结果 |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| `gp_gs_main_rise` | 67 | 9 | 14 | close, high, low, open | 5454 | PASS |
| `gp_zhuoyao_main` | 28 | 5 | 11 | close, high, low, open, turnover_rate, volume | 1867 | PASS |
| `gp_dingdi_startk` | 49 | 7 | 3 | close, high, low | 2634 | PASS |
| `gp_minute_main` | 48 | 9 | 12 | amount, close, high, low, prev_close, volume | 2106 | PASS |
| `gp_zhuoyao_fund_mom` | 12 | 2 | 5 | close, open, turnover_rate | 1243 | PASS |
| `gp_zhuoyao_trend_res` | 18 | 2 | 7 | close, high, low | 1293 | PASS |
| `gp_gs_institution` | 33 | 5 | 7 | close, high, low, open | 2515 | PASS |
| `gp_duowei_qibao` | 26 | 4 | 0 | close, high, low, open, volume | 1656 | PASS |
| `gp_three_finger_xuan` | 28 | 4 | 0 | close, high, low, open, turnover_rate, volume | 1895 | PASS |
| `gp_double_signal_xuan` | 13 | 1 | 0 | close, open, turnover_rate, volume | 972 | PASS |

## 三、关键口径替换依据

1. **CAPITAL → TURNOVER_RATE**：`CAPITAL`（流通股本）尚未接入。通达信换手率% = `VOL/CAPITAL*100`，故 `VOL/CAPITAL*1000 = TURNOVER_RATE*10`。资金强度 `(C-O)/O*VOL/CAPITAL*1000` 等价改写为 `(C-O)/O*TURNOVER_RATE*10`，数学量纲一致。涉及 4 个文件、6 处。
2. **INDEXC → 删除条件**：大盘收盘未接入，多维起爆选股删除「大盘跌超1.5%」辅助过滤，属口径降级。
3. **DATETODAY / DYNAINFO → 已接入字段**：分时主图删除 `DATETODAY` 交易日计数及依赖它的 `FS前收1~9`（原文算而未用）；`DYNAINFO(3/5/6)` 分别以 `PREV_CLOSE`、`HHV(H,0)`、`LLV(L,0)` 替代，并设 `reset_daily=true` 使当日累计与高低按交易日重置。属口径降级。
4. **DRAWLINE**：引擎列为禁用未来函数，资金动能两条趋势连线删除；数值线本身保留。
5. **DRAWICON 图标号**：引擎仅支持 1/2，顶底风向标 3→1，分时主图 45→1/2；仅样式降级。
6. **语句数上限**：GS主升选股把 15 层递归的买/卖条件内联进 IF，削减 30 条中间赋值，逐层语义与优先级不变，绘图与输出线全部保留。
7. **注释括号冲突**：主力捉妖原文注释块内嵌 `{...}` 被解析器误判为注释闭合，剥离后判定逻辑不变。

## 四、风险提示

- 以上均为个人研究用的技术标记/信号，**不构成投资建议**；历史表现不代表未来收益。
- `TURNOVER_RATE`（换手率）为资金强度公式的必需输入，若行情源未提供该字段，相关指标输出会为空，需先补齐数据接入。
- 分时主图依赖 `PREV_CLOSE` 与当日 `HHV/LLV` 近似原始 `DYNAINFO` 口径，且需挂在 1 分钟周期并开启 `reset_daily`；支撑/阻力为振幅等分的经验画法，不代表真实买卖盘。
- 降级指标（顶底风向标、分时主图、资金动能、多维起爆）与通达信原版在图标样式、趋势连线、大盘过滤、多周期前收引用上存在差异，跨版本回测结果不可直接对比。
- 选股类指标以 0/1 信号线形式挂在副图，`XG` 为最终信号；三个买点/两档共振等中间输出供观测，不应单独作为买卖指令。
