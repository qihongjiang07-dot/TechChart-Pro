import pandas as pd
import numpy as np
import ta
import math  # 使用 Python 标准库 math，不需要 pip install

class TechnicalAnalysisEngine:
    #增加一个辅助函数，计算EMA数组
    @staticmethod
    def _calc_ema_array(prices, period):
        length = len(prices)
        alpha = 2 / (period + 1)
        ema = np.zeros(length)
        
        # 初始值处理
        if np.isnan(prices[0]) or prices[0] == 0:
            ema[0] = 0
        else:
            ema[0] = prices[0]
            
        # 递推计算
        for t in range(1, length):
            if np.isnan(prices[t]) or prices[t] == 0:
                ema[t] = ema[t-1]
            else:
                ema[t] = alpha * prices[t] + (1 - alpha) * ema[t-1]
        return ema
    
    #新增计算ADX的完整函数
    @staticmethod
    def _calc_adx_full(high, low, close, n=14):
        """
        辅助函数：计算 ADX 全套指标 (+DI, -DI, ADX)
        基于 Wilder 平滑法
        """
        length = len(close)
        tr = np.zeros(length)
        pdm = np.zeros(length)
        ndm = np.zeros(length)
        tr_n = np.zeros(length)
        pdm_n = np.zeros(length)
        ndm_n = np.zeros(length)
        pdi = np.zeros(length)
        ndi = np.zeros(length)
        dx = np.zeros(length)
        adx = np.zeros(length)

        # 1. 计算 TR, +DM, -DM
        for i in range(1, length):
            hi = high[i]
            lo = low[i]
            # 修正脏数据
            if hi < lo: hi, lo = lo, hi

            high_low = hi - lo
            high_prev_close = abs(hi - close[i - 1])
            low_prev_close = abs(lo - close[i - 1])
            tr[i] = max(high_low, high_prev_close, low_prev_close)

            up_move = high[i] - high[i - 1]
            down_move = low[i - 1] - low[i]

            pdm[i] = up_move if (up_move > down_move and up_move > 0) else 0
            ndm[i] = down_move if (down_move > up_move and down_move > 0) else 0

        # 2. 初始化平滑序列 (前 n 天求和)
        # 注意：防止数组越界，如果数据长度不足 n+1，直接返回全0
        if length <= n + 1:
            return pdi, ndi, adx

        tr_n[n] = tr[:n+1].sum()
        pdm_n[n] = pdm[:n+1].sum()
        ndm_n[n] = ndm[:n+1].sum()

        # 3. Wilder 平滑
        for i in range(n + 1, length):
            tr_n[i] = tr_n[i-1] - (tr_n[i-1] / n) + tr[i]
            pdm_n[i] = pdm_n[i-1] - (pdm_n[i-1] / n) + pdm[i]
            ndm_n[i] = ndm_n[i-1] - (ndm_n[i-1] / n) + ndm[i]

        # 4. 计算 +DI, -DI
        for i in range(n, length):
            if tr_n[i] == 0:
                pdi[i] = 0; ndi[i] = 0
            else:
                pdi[i] = 100 * (pdm_n[i] / tr_n[i])
                ndi[i] = 100 * (ndm_n[i] / tr_n[i])

        # 5. 计算 DX
        for i in range(n, length):
            denom = pdi[i] + ndi[i]
            if denom == 0:
                dx[i] = 0
            else:
                dx[i] = 100 * abs(pdi[i] - ndi[i]) / denom

        # 6. 计算 ADX
        adx_start = 2 * n
        if length > adx_start:
            # 初始化 ADX
            adx[adx_start] = dx[n:adx_start+1].mean()
            # 平滑 ADX
            for i in range(adx_start + 1, length):
                adx[i] = ((adx[i - 1] * (n - 1)) + dx[i]) / n
        
        return pdi, ndi, adx
  
   #------------------------------------------
   #新增RSI计算函数
    @staticmethod
    def _calc_rsi_array(prices, period=14):
        length = len(prices)
        rsi = np.zeros(length)
        avg_gain = np.zeros(length)
        avg_loss = np.zeros(length)
        
        # 1. 计算每日涨跌
        delta = np.zeros(length)
        # 注意 numpy 数组运算：price[1:] - price[:-1] 结果长度是 length-1
        # 我们手动对齐索引
        delta[1:] = prices[1:] - prices[:-1]
        
        gain = np.maximum(delta, 0)
        loss = np.maximum(-delta, 0)
        
        # 2. 初始平均 (前 period 天的简单平均)
        # 注意索引边界，numpy切片是左闭右开
        if length > period:
            avg_gain[period] = np.nanmean(gain[1:period+1])
            avg_loss[period] = np.nanmean(loss[1:period+1])
        
        # 前 period 天设为 NaN (其实 zeros初始化已经是0了，但为了逻辑严谨不设为nan，
        # 因为后面清洗逻辑会把0处理掉，或者保持0即可，不影响显示)
        
        # 3. 递推计算 (Wilder 平滑)
        for t in range(period + 1, length):
            # 极端情况
            if np.isnan(prices[t]) or prices[t] == 0:
                avg_gain[t] = avg_gain[t-1]
                avg_loss[t] = avg_loss[t-1]
                rsi[t] = rsi[t-1]
                continue
            
            avg_gain[t] = (avg_gain[t-1] * (period-1) + gain[t]) / period
            avg_loss[t] = (avg_loss[t-1] * (period-1) + loss[t]) / period
            
            if avg_loss[t] == 0:
                rsi[t] = 100
            elif avg_gain[t] == 0:
                rsi[t] = 0
            else:
                rs = avg_gain[t] / avg_loss[t]
                rsi[t] = 100 - 100 / (1 + rs)
                
        return rsi
    #新增KDJ计算函数
    @staticmethod
    def _calc_kdj_full(high, low, close, period=9):
        length = len(close)
        k = np.zeros(length)
        d = np.zeros(length)
        j = np.zeros(length)
        rsv = np.zeros(length)
        
        # 初始值
        k[0] = d[0] = 50
        rsv[0] = 50
        
        for t in range(length):
            # 取过去 period 天的最高价和最低价
            start = max(0, t - period + 1)
            high_N = high[start:t+1]
            low_N = low[start:t+1]
            
            # 极端情况处理
            if (np.isnan(close[t]) or np.all(np.isnan(high_N)) or 
                np.all(np.isnan(low_N)) or (np.nanmax(high_N) - np.nanmin(low_N) == 0)):
                rsv[t] = rsv[t-1] if t > 0 else 50
            else:
                rsv[t] = (close[t] - np.nanmin(low_N)) / (np.nanmax(high_N) - np.nanmin(low_N)) * 100
            
            if t == 0:
                k[t] = d[t] = 50
            else:
                k[t] = 2/3 * k[t-1] + 1/3 * rsv[t]
                d[t] = 2/3 * d[t-1] + 1/3 * k[t]
            
            j[t] = 3 * k[t] - 2 * d[t]
            
        return k, d, j
    
    # ✨ 新增：OBV 计算逻辑 （含极端成交量裁剪）
    @staticmethod
    def _calc_obv_full(close, volume, window=20):
        length = len(close)
        obv = np.zeros(length)
        
        # 初始值
        obv[0] = 0 if np.isnan(volume[0]) else volume[0]
        
        for t in range(1, length):
            c0, c1 = close[t], close[t-1]
            v = volume[t]
            
            # 极端情况
            if np.isnan(c0) or np.isnan(c1) or np.isnan(v):
                obv[t] = obv[t-1]
                continue
                
            # 极端成交量裁剪
            if t > window:
                # 注意：切片是左闭右开，[t-window : t] 取前 window 天
                vol_avg = np.nanmean(volume[t-window:t])
                if not np.isnan(vol_avg):
                    v = min(v, 15 * vol_avg)
            
            if c0 > c1: obv[t] = obv[t-1] + v
            elif c0 < c1: obv[t] = obv[t-1] - v
            else: obv[t] = obv[t-1]

        # 2. 背离检测逻辑 (完全移植你的参考代码)
        # 内部辅助函数：找局部高低点
        def local_max_min(arr, w=5):
            max_flag = np.ones(len(arr), dtype=bool)
            min_flag = np.ones(len(arr), dtype=bool)
            for i in range(1, w + 1):
                # 这里的 roll 相当于 shift，比较前后 w 天的数据
                max_flag &= (arr >= np.roll(arr, i))
                max_flag &= (arr >= np.roll(arr, -i))
                min_flag &= (arr <= np.roll(arr, i))
                min_flag &= (arr <= np.roll(arr, -i))
            # 去除边缘
            max_flag[:w] = max_flag[-w:] = False
            min_flag[:w] = min_flag[-w:] = False
            return max_flag, min_flag

        # 获取价格和 OBV 的局部高低点
        price_local_max, price_local_min = local_max_min(close, w=5)
        obv_local_max, obv_local_min = local_max_min(obv, w=5)

        # 顶背离 (Bearish): 价格创新高 (是局部高点)，但 OBV 没创新高 (不是局部高点)
        # 注意：这里简化了逻辑，严格的背离需要比较两个高点的值，
        # 但你的参考代码逻辑是：当前是价格高点 AND 当前不是 OBV 高点 -> 视为潜在背离点
        bearish_div = (price_local_max & (~obv_local_max)).astype(int)

        # 底背离 (Bullish): 价格创新低 (是局部低点)，但 OBV 没创新低 (不是局部低点)
        bullish_div = (price_local_min & (~obv_local_min)).astype(int)  

        return obv, bullish_div, bearish_div
    
    # ✨ 新增：MFI 计算逻辑 (移植你的代码)
    @staticmethod
    def _calc_mfi_full(high, low, close, volume, n=14, overbought=80, oversold=20):
        # 转为 Pandas Series 以利用 rolling 方法 (虽然会有轻微性能损耗，但代码可读性最高)
        # 注意处理 numpy array
        high_s = pd.Series(high)
        low_s = pd.Series(low)
        close_s = pd.Series(close)
        vol_s = pd.Series(volume)
        
        # 1. 典型价格 TP
        tp = (high_s + low_s + close_s) / 3
        
        # 2. 原始资金流 RMF
        rmf = tp * vol_s
        
        # 3. 正/负资金流
        tp_prev = tp.shift(1)
        # fillna(0) 是为了处理第一天
        pos_mf = rmf.where(tp > tp_prev, 0)
        neg_mf = rmf.where(tp < tp_prev, 0)
        
        # 4. 滚动累计 (n天)
        pos_mf_n = pos_mf.rolling(window=n).sum()
        neg_mf_n = neg_mf.rolling(window=n).sum()
        
        # 5. 资金流比 MFR & MFI
        # 避免除0错误，将0替换为极小值或者NaN
        mfr = pos_mf_n / neg_mf_n.replace(0, np.nan)
        mfi = 100 - (100 / (1 + mfr))
        
        # 6. 极端情况处理 (fillna(100) 或 50)
        # 参考代码建议 fillna(100)，表示如果全是正资金流则 MFI=100
        mfi = mfi.fillna(50) # 也可以填 50 表示中性，这里按参考代码逻辑填 50 或 100 均可，50更安全避免绘图突变
        
        # 7. 信号生成 (返回给前端用来画点)
        # 1: Sell (超买), -1: Buy (超卖), 0: Neutral
        signals = np.zeros(len(mfi))
        signals[mfi > overbought] = 1  # Sell
        signals[mfi < oversold] = -1   # Buy
        
        return mfi.values, signals
    
    # ✨ 新增：A/D 指标 + 背离 (移植你的代码)
    @staticmethod
    def _calc_ad_advanced(high, low, close, volume, signal_window=5):
        # 1. 基础 A/D 计算
        range_diff = high - low
        # 防止除以 0
        range_diff[range_diff == 0] = 1e-9 
        
        mfm = ((close - low) - (high - close)) / range_diff
        mfv = mfm * volume
        ad = np.cumsum(mfv) # 这里不需要加 initial_ad，相对值即可

        # 2. 背离检测 (使用 Pandas rolling)
        # 为了方便，转 Series
        s_close = pd.Series(close)
        s_ad = pd.Series(ad)
        
        # 寻找局部极值 (center=True 表示看前后 signal_window 天)
        w = 2 * signal_window + 1
        local_max_price = s_close.rolling(window=w, center=True).max()
        local_min_price = s_close.rolling(window=w, center=True).min()
        local_max_ad = s_ad.rolling(window=w, center=True).max()
        local_min_ad = s_ad.rolling(window=w, center=True).min()
        
        # 转回 numpy 进行布尔运算
        # 顶背离：价格创新高(是局部最大)，但 AD 没创新高(小于局部最大AD)
        top_mask = (s_close == local_max_price) & (s_ad < local_max_ad)
        # 底背离：价格创新低(是局部最小)，但 AD 没创新低(大于局部最小AD)
        bottom_mask = (s_close == local_min_price) & (s_ad > local_min_ad)
        
        # 结果转为 0/1 信号
        # fillna(0) 是因为 rolling 会产生 NaN
        bearish_div = top_mask.fillna(False).astype(int).values
        bullish_div = bottom_mask.fillna(False).astype(int).values
        
        return ad, bullish_div, bearish_div
    
    # ✨ 新增：BOLL 计算逻辑
    @staticmethod
    def _calc_boll(close, n=20, k=2):
        length = len(close)
        mb = np.zeros(length)
        ub = np.zeros(length)
        lb = np.zeros(length)
        
        # 按照参考代码逻辑，使用循环+expanding window处理初始值
        for t in range(length):
            # 取从开始到当前的数据窗口 (max logic is redundant if start from 0, but keeping safety)
            start_idx = max(0, t - n + 1)
            window = close[start_idx : t + 1]
            
            if len(window) == 0: continue
            
            # 计算均值和标准差
            mean_val = np.nanmean(window)
            std_val = np.nanstd(window)
            
            mb[t] = mean_val
            ub[t] = mean_val + k * std_val
            lb[t] = mean_val - k * std_val
            
        return mb, ub, lb
    
    # 主计算函数
    @staticmethod
    def calculate_indicators(df: pd.DataFrame) -> list:
        # 0. 基础检查
        if df.empty or len(df) < 2:
            return []

        # 1. 强制类型转换 (防止全是 object 类型导致计算报错)
        # 使用 try-except 防止某一列完全缺失导致崩溃
        try:
            close = df['close'].astype(float).values # 新增转为 numpy 数组提高计算效率
            high = df['high'].astype(float)
            low = df['low'].astype(float)
            vol = df['vol'].astype(float)
        except Exception as e:
            print(f"数据类型转换错误: {e}")
            return []
        
        # ==========================================
        # 2. 计算指标 (TA-Lib)
        # ==========================================
        # ------------------------------------------
        # 🔥 使用自定义 EMA 逻辑 (5, 10, 20, 55)
        # ------------------------------------------
        ema_periods = [5, 10, 20, 55]
        for period in ema_periods:
            df[f'ema{period}'] = TechnicalAnalysisEngine._calc_ema_array(close, period)
        
        #==========================================
        # 计算MACD（10,55,9）
        dif = df['ema10'].values - df['ema55'].values
        # DEA = EMA(DIF, 9)
        dea = TechnicalAnalysisEngine._calc_ema_array(dif, 9)
        # MACD柱 = DIF - DEA (乘以2)
        macd_hist = 2 * (dif - dea) 
        # 写入 DataFrame (注意大小写，配合前端习惯，我这里用全大写方便区分)
        df['DIF'] = dif
        df['DEA'] = dea
        df['MACD_hist'] = macd_hist

        # 计算金叉/死叉信号 (可选，存入数据库供未来 AI 使用)
        signals = []
        for t in range(len(dif)):
            if t == 0:
                signals.append('none')
                continue
            
            if dif[t-1] < dea[t-1] and dif[t] > dea[t]:
                signals.append('golden_cross')
            elif dif[t-1] > dea[t-1] and dif[t] < dea[t]:
                signals.append('death_cross')
            else:
                signals.append('none')
        df['MACD_signal'] = signals

        # ✨ 成交量均线 (VOL MA)
        # 注意：这里我们要把 numpy array 转回 Series 传给 ta 库，或者直接用 df['vol']
        vol_series = pd.Series(vol)
        df['vol_ma5'] = ta.trend.sma_indicator(vol_series, window=5)
        df['vol_ma10'] = ta.trend.sma_indicator(vol_series, window=10)

        #ADX计算
        # 调用上面封装的函数计算
        pdi, ndi, adx = TechnicalAnalysisEngine._calc_adx_full(high, low, close, n=14)
        df['PDI'] = pdi  # +DI
        df['MDI'] = ndi  # -DI (Minus DI)
        df['ADX'] = adx

        # RSI计算
        df['rsi6'] = TechnicalAnalysisEngine._calc_rsi_array(close, period=6)
        df['rsi12'] = TechnicalAnalysisEngine._calc_rsi_array(close, period=12)
        df['rsi24'] = TechnicalAnalysisEngine._calc_rsi_array(close, period=24)
        
        # KDJ计算
        k, d, j = TechnicalAnalysisEngine._calc_kdj_full(high.values, low.values, close, period=9)
        df['K'] = k
        df['D'] = d
        df['J'] = j

        # OBV计算 （含背离检测）
        obv_val, obv_bull, obv_bear = TechnicalAnalysisEngine._calc_obv_full(close, vol, window=20 )
        df['OBV'] = obv_val
        df['OBV_Bullish'] = obv_bull
        df['OBV_Bearish'] = obv_bear

        # MFI计算 （含买卖信号）
        mfi_val, mfi_sig = TechnicalAnalysisEngine._calc_mfi_full(high, low, close, vol)
        df['MFI'] = mfi_val
        df['MFI_Signal'] = mfi_sig

        # A/D 指标计算 （含背离检测）
        ad_val, ad_bull, ad_bear = TechnicalAnalysisEngine._calc_ad_advanced(high, low, close, vol)
        df['AD'] = ad_val
        df['AD_Bullish'] = ad_bull
        df['AD_Bearish'] = ad_bear

        # 9. ✨ BOLL (新增)
        mb, ub, lb = TechnicalAnalysisEngine._calc_boll(close, n=20, k=2)
        df['BOLL_MB'] = mb
        df['BOLL_UB'] = ub
        df['BOLL_LB'] = lb

        # ==========================================
        # 3. 暴力清洗 (使用原生循环)
        # ==========================================
        # 这是一个笨办法，但是是唯一 100% 有效的办法
        # 它会把数据里的每一项都拿出来检查一遍
        
        records = df.to_dict(orient='records')
        cleaned_records = []

        for row in records:
            new_row = {}
            for key, value in row.items():
                # 检查是否是浮点数
                if isinstance(value, float):
                    # 如果是 NaN 或者 无穷大
                    if math.isnan(value) or math.isinf(value):
                        new_row[key] = None  # 替换为 JSON 认可的 null
                    else:
                        new_row[key] = value
                else:
                    new_row[key] = value
            cleaned_records.append(new_row)
                        
        return cleaned_records