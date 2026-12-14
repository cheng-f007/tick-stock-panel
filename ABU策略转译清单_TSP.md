# abu 量化框架 → Tick Stock Panel (TSP) 策略转译清单

- 来源框架: `bbfamily/abu` (本地克隆 `F:/WorkBuddy/spaces/2026_11_17_14-24-49/_abu_probe/abupy/`)
- 目标项目: `G:/tick-stock-panel/` (Python + Polars)
- 策略落地目录: `G:/tick-stock-panel/data/strategies/custom/`, 前缀统一 `abu_`
- 全部 12 个策略: 后端 `python_history_legacy`, 仅 `filter_history` 产出命中行; `timeframes=["1d"]`, `asset_types=["stock"]`
- 未改引擎源码, 未 commit/push, 未臆造任何回测收益数据

## 一、策略映射总表

| # | abu 原策略(源文件::类/函数) | TSP 策略文件 | 关键参数(默认) | 转译取舍 | 降级说明 |
|---|---|---|---|---|---|
| 1 | `FactorBuyBu/ABuFactorBuyBreak.py::AbuFactorBuyBreak.fit_day` 突破新高买入 | `abu_break_buy_v01.py` | `xd=20` | `close == rolling_max(close,xd).over(symbol)`; abu 用 `>=` 语义的 `max`, 取等号即等价; 前 xd-1 天由 null 自然剔除 | 买入用 `buy_tomorrow`, TSP 仅标记命中行, 不模拟次日成交 |
| 2 | `FactorBuyBu/ABuFactorBuyDM.py::AbuDoubleMaBuy.fit_day` 双均线金叉 | `abu_double_ma_buy_v01.py` | `fast=5, slow=60` | `slow.shift(1)>=fast.shift(1) 且 fast>slow`, MA 用 `rolling_mean(window_size=N).over(symbol)` | abu 月度"动态自适应"快慢线依赖大盘基准多项式拟合/pct_change 重采样, TSP 无基准序列, 降级为固定周期 |
| 3 | `FactorBuyBu/ABuFactorBuyTrend.py::AbuUpDownTrend.fit_day` 长涨短调买入 | `abu_trend_updown_v01.py` | `xd=20, past_factor=4, up_deg_threshold=3` | 用滚动窗口线性回归斜率角度近似 `is_up_trend/is_down_trend` (zoom=(n-1)/窗口max, rad2deg); 长窗>`thr` 且短窗<`-thr` 且收盘创 xd 日新低 | abu 用全历史序列一次 OLS 拟合; TSP 用滚动窗口拟合且 zoom 取窗口内 max, 符号/量纲一致但数值非严格等价 |
| 4 | `FactorBuyBu/ABuFactorBuyWD.py::AbuFactorBuyWD.fit_day` 周几效应买入 | `abu_weekday_buy_v01.py` | `buy_weekday=4` | 昨跌(`close.shift(1)<close.shift(2)`) + 今开低于昨收(`open<close.shift(1)`) + `date.dt.weekday()-1==buy_weekday` | abu 在 dw_period 窗口按周胜率≥0.55/均涨阈值动态选"高胜周几"并买前一周几; TSP 降级为参数指定周几 |
| 5 | `PickStockBu/ABuPickStockPriceMinMax.py::fit_pick` 价格区间选股 | `abu_price_range_v01.py` | `threshold_price_min=5, threshold_price_max=100, window=60` | `rolling_max(close,window)<pmax 且 rolling_min(close,window)>pmin` (严格开区间, 同 abu) | abu 对全历史判定; TSP 用滚动窗口近似, 引擎在 as_of 日取命中行; 选股非择时 |
| 6 | `PickStockBu/ABuPickRegressAngMinMax.py::fit_pick` 回归角度选股 | `abu_regress_ang_v01.py` | `threshold_ang_min=0, threshold_ang_max=90, window=60` | 滚动 OLS 斜率角度落在 `(amin,amax)` 开区间; 角度口径近似 `calc_regress_deg` (zoom+rad2deg) | abu 全序列一次拟合+全序列 max 缩放; TSP 滚动窗口近似, 非严格等价 |
| 7 | `FactorSellBu/ABuFactorAtrNStop.py::fit_day` n倍ATR止盈止损 | `abu_atr_stop_v01.py` | `stop_loss_n=2, stop_win_n=3, entry_lookback=10` | profit=`close - close.shift(entry_lookback)`; base=`atr14+atr21`; 止盈 `profit>win_n*base` 或止损 `profit<-loss_n*base`; 输出退出命中行 | abu 依赖真实订单 buy_price/方向; TSP 用回溯收盘价作代理成本, call=+1; 标注为 `EXIT_SIGNALS` |
| 8 | `FactorSellBu/ABuFactorPreAtrNStop.py::fit_day` 单日跌幅ATR止损 | `abu_pre_atr_stop_v01.py` | `pre_atr_n=1.5` | `(close.shift(1)-close) > pre_atr_n*atr21`; 输出退出命中行 | abu 按订单方向, TSP 固定 call=+1, 用 `close.shift(1)` 代 pre_close; `EXIT_SIGNALS` |
| 9 | `FactorSellBu/ABuFactorSellNDay.py::fit_day` 持有N天卖出 | `abu_nday_exit_v01.py` | `sell_n=5, xd=20` | 代理买点 `close==rolling_min(close,xd)`, 退出 `entry.shift(sell_n)`; `MAX_HOLD_DAYS=sell_n` | abu 逐笔 `keep_days` 计时; TSP 用"代理买点+固定偏移"近似, 非逐笔等价; `EXIT_SIGNALS` |
| 10 | `FactorBuyBu/ABuFactorBuyTrend.py::AbuDownUpTrend.fit_day` 长跌短涨反转 | `abu_down_up_trend_v01.py` | `xd=20, past_factor=4, down_deg_threshold=-3` | 与 #3 镜像: 长窗<`thr` 且短窗>`-thr` 且收盘创 xd 日新高 | 同 #3 滚动窗口口径差异 |
| 11 | `FactorSellBu/ABuFactorCloseAtrNStop.py::fit_day` 利润保护止盈 | `abu_close_atr_stop_v01.py` | `close_atr_n=3, hold_n=10` | entry=`close.shift(hold_n)`, max_close=`rolling_max(close,hold_n+1)`; `(max_close-entry)>atr21 且 (max_close-close)>close_n*atr21`; 输出退出命中行 | abu 按真实订单买入日逐笔算 max_close; TSP 固定回溯窗口代理; `EXIT_SIGNALS` |
| 12 | `FactorBuyBu/ABuFactorBuyDemo.py::AbuTwoDayBuy.fit_day` 两日加速上涨买入 | `abu_two_day_buy_v01.py` | 无参数 | `pct>0 且 0<pct.shift(1)<pct`, pct 自包含计算 | abu 原类被 `@AbuLeastPolyWrap` 包装(大盘多项式过滤), TSP 无大盘基准, 仅保留两日涨幅核心形态 |

## 二、关键 Polars 口径(已验证)
- EMA: `expr.ewm_mean(span=N, adjust=False).over("symbol")`
- MA: `expr.rolling_mean(window_size=N).over("symbol")`
- ATR: `TR=pl.max_horizontal(H-L, abs(H-prevC), abs(L-prevC))`, 再 `rolling_mean(window_size=N).over("symbol")`
- 突破新高: `close == close.rolling_max(window_size=xd).over("symbol")`
- 金叉: `slow.shift(1)>=fast.shift(1) 且 fast>slow`, 全部 `.over("symbol")`
- 所有 `shift/rolling_*/ewm_*` 均带 `.over("symbol")`; `rolling_*`/`ewm_mean` 用关键字 `window_size=`/`span=`
- 无 `getattr/setattr/eval/exec/__import__/open` 等内省/危险函数; 已通过引擎 AST 安全校验

## 三、自检结果(后端干净环境, 逐个)
命令: `cd G:/tick-stock-panel/backend && PYTHONPATH= .venv/Scripts/python.exe <selfcheck>`
方法: `StrategyEngine._load_file(path)` 完成 AST 安全校验 + 模块加载, 再用 3 只股票×200 日模拟 DF 调 `filter_history(df, 默认参数)`。

| 策略 | 结果 | 说明(默认参数命中行数) |
|---|---|---|
| abu_break_buy_v01 | PASS | 224 |
| abu_double_ma_buy_v01 | PASS | 4 |
| abu_trend_updown_v01 | PASS | 39 |
| abu_weekday_buy_v01 | PASS | 33 |
| abu_price_range_v01 | PASS | 423 |
| abu_regress_ang_v01 | PASS | 404 |
| abu_atr_stop_v01 | PASS | 0(平滑数据无触发; 宽松阈值 503 命中, 逻辑可用) |
| abu_pre_atr_stop_v01 | PASS | 0(宽松阈值 219 命中, 逻辑可用) |
| abu_nday_exit_v01 | PASS | 135 |
| abu_down_up_trend_v01 | PASS | 0(V反转场景 24 命中, 逻辑可用) |
| abu_close_atr_stop_v01 | PASS | 0(先涨后回撤场景 118 命中, 逻辑可用) |
| abu_two_day_buy_v01 | PASS | 141 |

**汇总: 12/12 PASS。** 4 个默认 0 命中的策略已在针对性场景/宽松阈值下证明布尔过滤逻辑可正常触发, 0 命中仅为平滑模拟数据缺少对应形态, 非报错。

## 四、未转译项(依赖训练/外部数据, 无法独立)
- `AbuFactorBuyBreakUmpDemo/AbuFactorBuyBreakHitPredictDemo` 等 UMP 裁判类: 依赖回测训练产物 `hit_ml`/裁判簇, 无训练模型不可独立运行。
- `AbuBTCDayBuy`: 依赖 `btc_ml` 模型 + 100 只相关股票投票, 需外部训练与行情, 跳过。
- `AbuFactorBuyBreakReocrdHitDemo`: 仅记录特征不决策, 无独立信号, 跳过。
- `AbuSDBreak`: 核心突破已由 #1 覆盖, 其 `lock` 依赖大盘拟合; `AbuWeekMonthBuy` 为日历定投无技术信号, 未单列。
- `ABuFactorBuyPutBreak/AbuFactorBuyPutXDBK`(向下突破): 期货做空语境, 股票正向策略不适用, 未单列。
- `AbuPickStockShiftDistance/AbuPickStockNTop`: 前者位移路程比可用但语义复杂, 后者需 symbol_pool 横截面依赖, 本轮优先买入/择时类, 未单列。
- `AbuUpDownGolden`: 需黄金分割关键点位 `calc_golden`, 与 #3 高度重叠, 未单列。

## 五、风险提示
- 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
- 卖出/风控类策略输出的是"退出命中行"(`EXIT_SIGNALS`), 非买入信号; 单独运行仅用于风控标注, 需与买入策略配合。
- 所有策略命中行均为技术信号标记, TSP 引擎按 `as_of` 日过滤展示; 不含成交价、滑点、收益等臆造回测数据。
