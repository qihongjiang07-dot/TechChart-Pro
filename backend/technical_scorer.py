import pandas as pd
import numpy as np

class TechnicalScorer:
    """
    技术面评分与分析生成器 (核心大脑)
    基于《技术面分析矩阵（增强版）》
    """
    
    def __init__(self, df: pd.DataFrame):
        # 确保数据有效
        if df.empty:
            self.valid = False
            return
        
        self.valid = True
        self.df = df
        # 基础数据指针
        self.latest = df.iloc[-1] # T0  今日
        self.prev = df.iloc[-2] if len(df) > 1 else df.iloc[-1]# T-1
        self.prev_2 = df.iloc[-3] if len(df) > 2 else self.prev # T-2
        self.prev_3 = df.iloc[-4] if len(df) > 3 else self.prev_2 # T-3   
        # 结果容历史数据
        self.history = df
        # 🔥【核心修复】新增这一行：定义 history_60
        self.history_60 = df.iloc[-60:]

        self.analysis_result = {
            "total_score": 0,
            "rating": "中性",
            "dimensions": {
                "trend": {"score": 0, "state": "无趋势", "desc": ""},
                "structure": {"score": 0, "state": "震荡", "desc": "暂未识别明显结构"}, # 结构层较复杂，暂时留空或做基础判断
                "momentum": {"score": 0, "state": "中性", "desc": ""},
                "volume": {"score": 0, "state": "平量", "desc": ""},
                "pattern": {"score": 0, "state": "无", "desc": ""}
            },
            "signals": [] # 关键信号摘要 (用于喂给 AI)
        }

    def analyze(self):
        if not self.valid: return None
        
        self._analyze_trend()     # 趋势层
        self._analyze_structure() # ✨ 结构层 (新增)
        self._analyze_momentum()  # 动能层
        self._analyze_volume()    # ✨ 量能层
        self._analyze_pattern()   # ✨ 形态层
        
        self._calculate_total()   # 综合评分
        return self.analysis_result

    # ==========================================
    # 1. 趋势层 (Trend Layer) - ±20分
    # ==========================================
    def _analyze_trend(self):
        res = self.analysis_result["dimensions"]["trend"]
        signals = self.analysis_result["signals"]
        score = 0
        state_desc = []
        
        # EMA 结构
        e5, e10, e20 = self.latest.get('ema5'), self.latest.get('ema10'), self.latest.get('ema20')
        prev_e5, prev_e10 = self.prev.get('ema5'), self.prev.get('ema10')
        
        # 计算斜率
        slope5 = (e5 - prev_e5)/prev_e5 if prev_e5 else 0
        slope10 = (e10 - prev_e10)/prev_e10 if prev_e10 else 0

        if e5 > e10 > e20:
            if slope5 > 0.001:
                score += 10
                state_desc.append("EMA强多头")
            else:
                score += 5
                state_desc.append("EMA多头收敛")
        elif e5 < e10 < e20:
            if slope5 < -0.001:
                score -= 10
                state_desc.append("EMA强空头")
            else:
                score -= 5
                state_desc.append("EMA空头收敛")
        
        # --- 1.2 MACD 趋势方向 (✨ 补全) ---
        # 逻辑：判断柱子连续伸缩
        bar = self.latest.get('MACD_hist')
        bar_1 = self.prev.get('MACD_hist')
        bar_2 = self.prev_2.get('MACD_hist')
        bar_3 = self.prev_3.get('MACD_hist')
        dif = self.latest.get('DIF')
        dea = self.latest.get('DEA')
        
        # 强多头趋势: DIF>DEA 且柱子连续3日放大
        if dif > dea and bar > 0:
            if bar > bar_1 > bar_2:
                score += 5
                state_desc.append("MACD多头增强")
            # 多头衰竭: 柱子连续3日缩短
            elif bar < bar_1 < bar_2:
                state_desc.append("MACD多头衰竭")
            else:
                score += 2 # 只要金叉就给点分
        
        # 强空头趋势
        elif dif < dea and bar < 0:
            if bar < bar_1 < bar_2: # 负得更多
                score -= 5
                state_desc.append("MACD空头增强")
            elif bar > bar_1 > bar_2: # 负得更少
                state_desc.append("MACD空头衰竭")
            else:
                score -= 2

        # ADX 趋势强度
        adx = self.latest.get('ADX')
        if adx > 25:
            score *= 1.2
            state_desc.append(f"趋势强劲(ADX={adx:.0f})")
        elif adx < 20:
            score *= 0.8
            state_desc.append("趋势较弱")

        res["score"] = min(20, max(-20, score))
        res["state"] = "，".join(state_desc) if state_desc else "无明显趋势"

    # ==========================================
    # 2. 结构层 (Structure Layer) - ±20分
    def _analyze_structure(self):
        res = self.analysis_result["dimensions"]["structure"]
        signals = self.analysis_result["signals"]
        score = 0
        
        # 我们需要看最近的高低点结构
        # 简单算法：取最近 5 天和 10 天的最高/最低价来模拟波峰波谷
        recent_high = self.df['high'].iloc[-5:].max()
        recent_low = self.df['low'].iloc[-5:].min()
        prev_high = self.df['high'].iloc[-10:-5].max()
        prev_low = self.df['low'].iloc[-10:-5].min()
        
        # HH (Higher High), HL (Higher Low) -> 上升结构
        if recent_high > prev_high and recent_low > prev_low:
            score += 15
            res["state"] = "上升结构 (HH-HL)"
            signals.append("价格重心上移，维持上升结构")
            
        # LL (Lower Low), LH (Lower High) -> 下降结构
        elif recent_low < prev_low and recent_high < prev_high:
            score -= 15
            res["state"] = "下降结构 (LL-LH)"
            signals.append("价格重心下移，维持下降结构")
            
        # 结构破坏 (Break of Structure)
        # 例如：创新高但同时也创新低（扩音喇叭口），或者没创新高也没创新低（收敛）
        else:
            # 震荡判断：高低点波动幅度小
            range_pct = (recent_high - recent_low) / self.latest['close']
            if range_pct < 0.05:
                res["state"] = "窄幅震荡"
                res["desc"] = "价格在区间内波动"
            else:
                res["state"] = "结构混沌"
                res["desc"] = "无清晰方向"
        
        res["score"] = score



    # ==========================================
    # 3. 动能层 (Momentum Layer) - ±20分
    # ==========================================
    def _analyze_momentum(self):
        res = self.analysis_result["dimensions"]["momentum"]
        signals = self.analysis_result["signals"]
        score = 0
        
        # RSI
        rsi = self.latest.get('rsi12')
        if rsi > 70:
            score += 5
            signals.append(f"RSI({rsi:.1f})超买")
        elif rsi < 30:
            score -= 5 # 超卖通常看作下跌动能强，但也可能是反弹前兆，这里按动能方向给分
            signals.append(f"RSI({rsi:.1f})超卖")
        elif rsi > 50:
            score += 2
        else:
            score -= 2
            
        # KDJ
        k, d = self.latest.get('K'), self.latest.get('D')
        prev_k, prev_d = self.prev.get('K'), self.prev.get('D')
        
        if k > d and prev_k <= prev_d:
            score += 5
            signals.append("KDJ金叉")
        elif k < d and prev_k >= prev_d:
            score -= 5
            signals.append("KDJ死叉")

        res["score"] = min(20, max(-20, score))
        res["state"] = "多头占优" if score > 0 else "空头占优"

        # MACD 动能 (柱状图变化率)
        curr_bar = self.latest.get('MACD_hist')
        prev_bar = self.prev.get('MACD_hist')
        if abs(curr_bar) > abs(prev_bar) * 1.1: # 增长超过10%
            score += 5 if curr_bar > 0 else -5
            signals.append("MACD动能加速释放")

        res["score"] = min(20, max(-20, score))
        res["state"] = "多头占优" if score > 0 else "空头占优"

    # ==========================================
    # 4. 量能层 (Volume Layer) - ±20分
    # ==========================================
    def _analyze_volume(self):
        res = self.analysis_result["dimensions"]["volume"]
        signals = self.analysis_result["signals"]
        score = 0
        
        # A. OBV
        # 趋势
        if self.latest.get('OBV') > self.prev.get('OBV'): score += 2
        else: score -= 2
        
        # 背离 (后端已计算)
        if self.latest.get('OBV_Bullish'):
            score += 10
            signals.append("OBV出现底背离(看涨信号)")
        if self.latest.get('OBV_Bearish'):
            score -= 10
            signals.append("OBV出现顶背离(看跌信号)")
            
        # B. MFI (资金流)
        mfi = self.latest.get('MFI')
        if mfi > 60:
            score += 5
            res["desc"] = "资金强买入"
        elif mfi < 40:
            score -= 5
            res["desc"] = "资金强卖出"
            
        # C. A/D 背离
        if self.latest.get('AD_Bullish'):
            score += 5
            signals.append("A/D指标底背离")
        if self.latest.get('AD_Bearish'):
            score -= 5
            signals.append("A/D指标顶背离")

        res["score"] = min(20, max(-20, score))
        res["state"] = "资金流入" if score > 0 else "资金流出"

    # ==========================================
    # 5. 形态层 (Pattern Layer) - ±20分
    # ==========================================
    def _analyze_pattern(self):
        res = self.analysis_result["dimensions"]["pattern"]
        signals = self.analysis_result["signals"]
        score = 0
        detected_patterns = []
        
        # 1. 准备数据 (Open, High, Low, Close)
        c = self.latest['close']; o = self.latest['open']; h = self.latest['high']; l = self.latest['low']
        c_1 = self.prev['close']; o_1 = self.prev['open']; h_1 = self.prev['high']; l_1 = self.prev['low']
        c_2 = self.prev_2['close']; o_2 = self.prev_2['open']
        
        # 实体与影线
        body = abs(c - o)
        upper_shadow = h - max(c, o)
        lower_shadow = min(c, o) - l
        # 昨天的实体
        body_1 = abs(c_1 - o_1)
        
        # 趋势背景判断 (用 MA20 斜率简单判断)
        # 很多形态必须在特定趋势下才有效（如锤子线必须在下跌中）
        is_downtrend = self.latest['ema20'] < self.prev_2['ema20']
        is_uptrend = self.latest['ema20'] > self.prev_2['ema20']

        # ---------------------------
        # A. K线组合 (1-3日)
        # ---------------------------

        # 1. 吞没形态 (Engulfing)
        # 看涨吞没：跌 -> 涨，且包住
        if (c_1 < o_1) and (c > o) and (c > o_1) and (o < c_1):
            if is_downtrend: # 最好是在下跌趋势中
                score += 5
                detected_patterns.append("看涨吞没(趋势反转)")
        # 看跌吞没：涨 -> 跌，且包住
        elif (c_1 > o_1) and (c < o) and (c < o_1) and (o > c_1):
            if is_uptrend:
                score -= 5
                detected_patterns.append("看跌吞没(见顶信号)")

        # 2. 锤子线 (Hammer) & 流星线 (Shooting Star)
        # 锤子：实体小，下影线 >= 2倍实体，处于下跌末端
        if is_downtrend and (lower_shadow >= 2 * body) and (upper_shadow < body * 0.5):
            score += 5
            detected_patterns.append("锤子线(底部探明)")
        # 流星：实体小，上影线 >= 2倍实体，处于上涨末端
        if is_uptrend and (upper_shadow >= 2 * body) and (lower_shadow < body * 0.5):
            score -= 5
            detected_patterns.append("流星线(顶部抛压)")

        # 3. 早晨之星 (Morning Star) - 3日组合
        # 阴(大) -> 十字/小星 -> 阳(大，且收盘价进入第一根阴线实体一半以上)
        is_p2_long_down = (c_2 < o_2) and (abs(c_2 - o_2) > c_2 * 0.015) # 前天大阴
        is_p1_star = (abs(c_1 - o_1) < abs(c_2 - o_2) * 0.3) # 昨天实体很小
        is_curr_long_up = (c > o) and (c > (o_2 + c_2)/2) # 今天大阳且收盘高于前天中点
        
        if is_downtrend and is_p2_long_down and is_p1_star and is_curr_long_up:
            score += 8 # 强信号
            detected_patterns.append("早晨之星(强烈看涨)")

        # 4. 黄昏之星 (Evening Star)
        # 阳(大) -> 十字/小星 -> 阴(大，且深入第一根阳线)
        is_p2_long_up = (c_2 > o_2) and (abs(c_2 - o_2) > c_2 * 0.015)
        is_p1_star_high = (abs(c_1 - o_1) < abs(c_2 - o_2) * 0.3) # 且位置较高（简化判断）
        is_curr_long_down = (c < o) and (c < (o_2 + c_2)/2)
        
        if is_uptrend and is_p2_long_up and is_p1_star_high and is_curr_long_down:
            score -= 8
            detected_patterns.append("黄昏之星(强烈看跌)")

        # ---------------------------
        # B. 图表形态 (Chart Patterns) - 需要回溯历史
        # ---------------------------
        # 为了简化计算，我们取过去 20-60 天的数据找高低点
        # 注意：这只是算法近似，无法做到人眼识别那么精准
        
        closes = self.history_60['close'].values
        lows = self.history_60['low'].values
        highs = self.history_60['high'].values
        
        if len(closes) >= 30:
            # 5. 双底 (Double Bottom) W底
            # 条件：当前是低点，且过去（比如10-40天前）有一个相似的低点
            # 寻找过去60天的最低点
            min_idx = np.argmin(lows)
            min_val = lows[min_idx]
            
            # 如果最低点不是今天，且今天接近最低点 (相差 < 3%)
            if min_idx < len(lows) - 5: # 最低点出现在至少5天前
                diff_pct = (l - min_val) / min_val
                if diff_pct < 0.03 and diff_pct > -0.01: # 接近前低
                    # 检查中间是否有反弹（颈线），简化为中间有高点
                    score += 10
                    detected_patterns.append("潜在双底结构(W底)")

            # 6. 双顶 (Double Top) M头
            max_idx = np.argmax(highs)
            max_val = highs[max_idx]
            
            if max_idx < len(highs) - 5:
                diff_pct = abs(h - max_val) / max_val
                if diff_pct < 0.03: # 接近前高
                    score -= 10
                    detected_patterns.append("潜在双顶结构(M头)")

            # 7. 头肩顶/底 (Head and Shoulders) - 算法简化版
            # 头肩底：左肩(L) > 头(H) < 右肩(R)
            # 这是一个非常复杂的形态，这里用“最近三个局部低点”的关系来近似
            # 这种判断在纯代码中很难做到 100% 准确，作为辅助参考
            
            # 我们简单判断：如果当前处于相对低位，且形态呈现 V 型反转失败后再反转
            # 这里为了代码稳定性，暂时只做双底/双顶的量化，头肩顶底交给 AI 通过 K 线序列去模糊识别会更准
            pass

        # 结果汇总
        if detected_patterns:
            res["desc"] = "，".join(detected_patterns)
            signals.extend(detected_patterns)
        else:
            res["desc"] = "无明显K线形态"
            
        # 限制分数
        res["score"] = min(20, max(-20, score))
        if score > 0: res["state"] = "看涨形态"
        elif score < 0: res["state"] = "看跌形态"
        else: res["state"] = "无"

    # ==========================================
    # 综合计算
    # ==========================================
    def _calculate_total(self):
        total = 0
        dims = self.analysis_result["dimensions"]
        
        # 简单累加四个维度的分数 (满分80，映射到100分制需要 x 1.25)
        total += dims["trend"]["score"]
        total += dims["momentum"]["score"]
        total += dims["volume"]["score"]
        total += dims["pattern"]["score"]
        
        # 映射到 -100 ~ 100
        final_score = total * 1.25
        final_score = min(100, max(-100, final_score))
        
        self.analysis_result["total_score"] = int(final_score)
        
        if final_score > 60: self.analysis_result["rating"] = "强烈看多"
        elif final_score > 20: self.analysis_result["rating"] = "偏多"
        elif final_score > -20: self.analysis_result["rating"] = "中性震荡"
        elif final_score > -60: self.analysis_result["rating"] = "偏空"
        else: self.analysis_result["rating"] = "强烈看空"