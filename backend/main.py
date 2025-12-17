import os
import json # ✨ 必须加入，使用来缓存评分结果和AI报告
from typing import List, Optional
from datetime import datetime
from dotenv import load_dotenv
from contextlib import asynccontextmanager # ✨ 新增导入
from apscheduler.schedulers.asyncio import AsyncIOScheduler # ✨ 引入调度器
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import SQLModel, Session, create_engine, select, delete, func
import tushare as ts
import pandas as pd
from openai import OpenAI # ✨ 引入 OpenAI 客户端
from database import engine

# 引入模块
from models import StockDaily, StockBasic, Watchlist, AIReportCache # ✨ 引入 AIReportCache 模型
from analysis_engine import TechnicalAnalysisEngine 
from technical_scorer import TechnicalScorer # ✨ 引入评分器

from datetime import datetime

# ===========================
# 1. 基础配置
# ===========================
load_dotenv()
TS_TOKEN = os.getenv("TS_TOKEN")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY") # ✨ 获取 AI Key

# 数据库配置
sqlite_file_name = "database.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"
engine = create_engine(sqlite_url, connect_args={"check_same_thread": False})

# Tushare 配置
ts.set_token(TS_TOKEN)
pro = ts.pro_api()

# ✨ DeepSeek 配置
if not DEEPSEEK_API_KEY:
    print("⚠️ 警告: 未检测到 DEEPSEEK_API_KEY,AI 功能将不可用")
    client = None
else:
    # DeepSeek 兼容 OpenAI SDK
    client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")

# ==========================================
# 🔄 核心逻辑：同步股票列表
# ==========================================
def sync_stock_list_job():
    """后台任务：同步全市场股票列表"""
    print("⏰ [定时任务] 开始同步股票列表...")
    try:
        # 获取 Tushare 接口
        pro = ts.pro_api() # 确保你的 token 已经在环境变量里
        
        # 拉取列表
        df = pro.stock_basic(exchange='', list_status='L', fields='ts_code,symbol,name,area,industry')
        
        with Session(engine) as session:
            for _, row in df.iterrows():
                stock = StockBasic(
                    ts_code=row['ts_code'],
                    symbol=row['symbol'],
                    name=row['name'],
                    area=row['area'],
                    industry=row['industry']
                )
                session.merge(stock)
            session.commit()
        print(f"✅ [定时任务] 同步完成，当前收录 {len(df)} 只股票")
    except Exception as e:
        print(f"❌ [定时任务] 同步失败: {e}")

# ==========================================
# 📈 核心任务：每日 16:00 全量同步股票数据1215新增
# ==========================================
def sync_all_daily_data_job():
    """
    定时任务：每天收盘后，拉取全市场当天的行情数据存入数据库
    """
    # 1. 获取今天的日期，格式 YYYYMMDD
    today = datetime.now().strftime('%Y%m%d')
    print(f"⏰ [全量同步] 开始尝试拉取 {today} 的全市场行情...")

    try:
        pro = ts.pro_api()
        
        # 2. 调用 Tushare，不传 ts_code，只传 trade_date
        # 这会一次性返回 5000+ 条数据
        df = pro.daily(trade_date=today)
        
        if df.empty:
            print(f"⚠️ [全量同步] Tushare 返回空数据。可能是节假日或数据尚未更新。")
            return

        print(f"📥 获取到 {len(df)} 条行情数据，正在写入数据库...")

        # 3. 批量写入数据库
        with Session(engine) as session:
            # 遍历 DataFrame
            for _, row in df.iterrows():
                daily = StockDaily(
                    ts_code=row['ts_code'],
                    trade_date=row['trade_date'],
                    open=row['open'],
                    high=row['high'],
                    low=row['low'],
                    close=row['close'],
                    pre_close=row['pre_close'],
                    change=row['change'],
                    pct_chg=row['pct_chg'],
                    vol=row['vol'],
                    amount=row['amount']
                )
                session.merge(daily) # 使用 merge 防止主键冲突
            
            session.commit()
            
        print(f"✅ [全量同步] {today} 数据更新完成！")

    except Exception as e:
        print(f"❌ [全量同步] 失败: {e}")

# ==========================================
# 🚀 Lifespan (生命周期管理)
# ==========================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- 1. 启动时的逻辑 ---
    print("🚀 服务启动中...")
    SQLModel.metadata.create_all(engine) # 建表
    
    # 🔍 自动检查：如果是第一次运行（库是空的），立刻同步！
    with Session(engine) as session:
        count = session.exec(select(func.count()).select_from(StockBasic)).one()
        if count == 0:
            print("📦 检测到空数据库，正在初始化股票列表（这可能需要几十秒）...")
            sync_stock_list_job()
        else:
            print(f"✅ 数据库检查完毕，已有 {count} 条股票数据")

    # ⏰ 启动定时调度器
    scheduler = AsyncIOScheduler()
    # 设置每天凌晨 01:00 执行一次
    scheduler.add_job(sync_stock_list_job, CronTrigger(hour=1, minute=0))
    # ✨ 任务 2: 每天下午 16:00 更新全市场行情
    # day_of_week='mon-fri' : 仅周一到周五执行
    # hour=16, minute=0     : 下午 4 点整执行
    scheduler.add_job(
        sync_all_daily_data_job, 
        CronTrigger(day_of_week='mon-fri', hour=16, minute=0)
    )

    scheduler.start()
    print("⏰ 定时任务已启动:")
    print("   1. [01:00] 更新股票列表")
    print("   2. [16:00] 更新全市场行情 (周一至周五)")

    yield # 服务运行中...

    # --- 2. 关闭时的逻辑 ---
    print("🛑 服务正在关闭...")
    scheduler.shutdown()

# 在初始化 FastAPI 时传入 lifespan
app = FastAPI(
    title="TechChartPro API",
    lifespan=lifespan  # ✨ 关键：在这里绑定
)

# CORS 配置 (允许前端访问)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===========================
# 2. 系统初始化与搜索
# ===========================
@app.post("/system/sync_basic")
def sync_all_stocks():
    try:
        print("正在拉取全量股票列表...")
        df = pro.stock_basic(exchange='', list_status='L', fields='ts_code,symbol,name,area,industry')
        with Session(engine) as session:
            session.exec(delete(StockBasic))
            for _, row in df.iterrows():
                session.merge(StockBasic(**row.to_dict()))
            session.commit()
        return {"msg": f"成功同步 {len(df)} 只股票"}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/search")
def search_stock(q: str = Query(..., alias="q", description="股票代码或名称")):
    with Session(engine) as session:
        statement = select(StockBasic).where(
            (StockBasic.ts_code.contains(q)) | 
            (StockBasic.symbol.contains(q)) | 
            (StockBasic.name.contains(q))
        ).limit(10)
        return session.exec(statement).all()

# ===========================
# 3. 自选股管理 (Watchlist)
# ===========================
@app.get("/watchlist")
def get_watchlist():
    """
    获取自选股列表（带最新行情数据）
    """
    with Session(engine) as session:
        # 1. 先查出所有自选股
        watchlist_items = session.exec(select(Watchlist)).all()
        
        result_list = []
        
        for item in watchlist_items:
            # 2. 遍历每一个自选股，去日线表(StockDaily)查它最新的一条数据
            latest_daily = session.exec(
                select(StockDaily)
                .where(StockDaily.ts_code == item.ts_code)
                .order_by(StockDaily.trade_date.desc()) # 按日期倒序
                .limit(1) # 只取第一条（也就是最新的）
            ).first()
            
            # 3. 组装返回数据
            stock_data = {
                "ts_code": item.ts_code,
                "symbol": item.symbol,
                "name": item.name,
                # 如果查到了行情，就填入收盘价和涨跌幅；没查到就给 None
                "price": latest_daily.close if latest_daily else None,
                "pct": latest_daily.pct_chg if latest_daily else None
            }
            result_list.append(stock_data)
            
        return result_list

# backend/main.py

@app.post("/watchlist/add")
def add_to_watchlist(ts_code: str):
    """
    严谨版 (修复 not bound to Session 错误)：
    核心思路：在 commit 之前，把需要用的数据（名字、代码）先提取成普通变量。
    commit 之后只使用这些普通变量，不再碰数据库对象。
    """
    # 定义这些变量在 try 外面，防止异常处理时引用报错
    stock_name = ""
    stock_symbol = ""
    
    try:
        with Session(engine) as session:
            # ===========================
            # 1. 基础信息处理 (StockBasic)
            # ===========================
            basic = session.get(StockBasic, ts_code)
            
            # 补录逻辑
            if not basic:
                try:
                    pro = ts.pro_api()
                    df_basic = pro.stock_basic(ts_code=ts_code)
                    if not df_basic.empty:
                        row = df_basic.iloc[0]
                        basic = StockBasic(
                            ts_code=row['ts_code'], symbol=row['symbol'], name=row['name'],
                            area=row['area'], industry=row['industry']
                        )
                        session.add(basic)
                        session.commit()
                        session.refresh(basic)
                except Exception as e:
                    print(f"⚠️ 基础信息补录警告: {e}")
            
            if not basic:
                raise HTTPException(status_code=404, detail="本地未找到该股票信息")

            # 🔥🔥🔥 关键修改：立刻提取数据到普通变量！🔥🔥🔥
            # 只要取出来，存到 string 里，后面随便怎么 commit 都不会报错了
            stock_name = basic.name
            stock_symbol = basic.symbol
            target_ts_code = basic.ts_code

            # ===========================
            # 2. 写入自选股名单 (Watchlist)
            # ===========================
            # 这里使用提取出来的 target_ts_code 等变量，而不是 basic.ts_code
            item = Watchlist(ts_code=target_ts_code, symbol=stock_symbol, name=stock_name)
            session.merge(item)
            session.commit() 
            
            # ===========================
            # 3. 检查并同步行情 (StockDaily)
            # ===========================
            # 检查本地是否有最新的
            latest_daily = session.exec(
                select(StockDaily)
                .where(StockDaily.ts_code == target_ts_code)
                .order_by(StockDaily.trade_date.desc())
                .limit(1)
            ).first()

            # 判断是否需要补录
            need_sync = False
            if not latest_daily:
                # 使用普通变量 stock_name 打印日志，绝对安全
                print(f"🔍 {stock_name} ({target_ts_code}) 本地无数据，触发补录...")
                need_sync = True
            
            if need_sync:
                try:
                    pro = ts.pro_api()
                    df = pro.daily(ts_code=target_ts_code)
                    if not df.empty:
                        df = df.sort_values(by='trade_date', ascending=False).head(50)
                        for _, row in df.iterrows():
                            daily = StockDaily(
                                ts_code=row['ts_code'],
                                trade_date=row['trade_date'],
                                open=row['open'], high=row['high'], low=row['low'], close=row['close'],
                                pre_close=row['pre_close'], change=row['change'], pct_chg=row['pct_chg'],
                                vol=row['vol'], amount=row['amount']
                            )
                            session.merge(daily)
                        
                        session.commit() 
                        print(f"✅ {stock_name} 数据同步完成")
                except Exception as e:
                    print(f"❌ 联网同步失败: {e}")

            # ===========================
            # 4. 读取最终数据并返回
            # ===========================
            final_daily = session.exec(
                select(StockDaily)
                .where(StockDaily.ts_code == target_ts_code)
                .order_by(StockDaily.trade_date.desc())
                .limit(1)
            ).first()

            # 组装返回数据
            response_data = {
                "ts_code": target_ts_code,
                "symbol": stock_symbol,  # 使用变量
                "name": stock_name,      # 使用变量
                "price": final_daily.close if final_daily else None,
                "pct": final_daily.pct_chg if final_daily else None,
                "last_date": final_daily.trade_date if final_daily else None
            }
            
            return {
                "status": "success", 
                "message": f"已添加 {stock_name}",
                "data": response_data 
            }

    except Exception as e:
        # 即使报错，打印 stock_name 也是安全的
        print(f"❌ 处理异常 [{stock_name}]: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/watchlist/remove/{ts_code}")
def remove_from_watchlist(ts_code: str):
    """移除自选股"""
    with Session(engine) as session:
        statement = delete(Watchlist).where(Watchlist.ts_code == ts_code)
        session.exec(statement)
        session.commit()
    return {"status": "removed", "ts_code": ts_code}

# ===========================
# 4. 核心数据同步与分析
# ===========================
@app.post("/sync/daily/{ts_code}")
def sync_stock_daily(ts_code: str):
    """从 Tushare 获取日线数据存入数据库"""
    try:
        # 拉取最近 3 年数据，保证 MA60/MA120 等长周期指标能算出
        df = ts.pro_bar(ts_code=ts_code, adj='qfq', start_date='20220101', api=pro)
        
        if df is None or df.empty:
            raise HTTPException(404, "Tushare 未返回数据，请检查代码或权限")
        
        df['trade_date'] = df['trade_date'].astype(str)
        
        with Session(engine) as session:
            count = 0
            for _, row in df.iterrows():
                data = row.to_dict()
                # 清洗 pandas 的 NaN 值，防止数据库报错
                clean_data = {k: v for k, v in data.items() if pd.notna(v)}
                session.merge(StockDaily(**clean_data))
                count += 1
            session.commit()
        return {"msg": "同步成功", "count": count}
    except Exception as e:
        print(f"Sync Error: {e}")
        raise HTTPException(500, str(e))

@app.get("/stock/{ts_code}")
def get_stock_analysis(ts_code: str):
    """
    前端画图接口：
    1. 从数据库取 K 线
    2. 调用 AnalysisEngine 算 MACD/RSI/MA
    3. 返回清洗后的 JSON
    """
    with Session(engine) as session:
        # 1. 查库
        statement = select(StockDaily).where(StockDaily.ts_code == ts_code).order_by(StockDaily.trade_date.asc())
        results = session.exec(statement).all()
        
        if not results:
            return [] # 没数据就返回空数组，前端会提示去同步

        # 2. 转 DataFrame
        df = pd.DataFrame([r.dict() for r in results])
        
        # 3. 调用我们写好的分析引擎 (这就是我们里程碑 2 做的事！)
        clean_data = TechnicalAnalysisEngine.calculate_indicators(df)
        
        return clean_data
    
# ===========================
# 5. ✨ AI 分析接口 (核心新增)
# ===========================
@app.post("/ai/analysis/{ts_code}")
def generate_ai_report(ts_code: str):
    """
    生成 AI 分析报告,带缓存机制
    1. 先查缓存,有且不超过1天就直接返回缓存
    2. 没有就跑分析+评分器, 生成提示词, 调用 DeepSeek API
    3. 把结果存缓存, 返回给前端
    """
    if not client:raise HTTPException(503, "DeepSeek API 未配置")

    with Session(engine) as session:
        # 1. 获取该股票最新的行情日期 (这是缓存的唯一凭证)
        latest_daily = session.exec(
            select(StockDaily)
            .where(StockDaily.ts_code == ts_code)
            .order_by(StockDaily.trade_date.desc())
            .limit(1)
        ).first()
        
        if not latest_daily: raise HTTPException(404, "请先同步数据")
        
        latest_date = latest_daily.trade_date
        
        # ==========================================
        # 🛑 缓存检查 (Cache Hit)
        # ==========================================
        # 逻辑：如果数据库里已经有 "这只股票 + 这个日期" 的报告，直接返回！
        cached_report = session.exec(
            select(AIReportCache)
            .where(AIReportCache.ts_code == ts_code)
            .where(AIReportCache.report_date == latest_date)
        ).first()
        
        if cached_report:
            print(f"✨ 命中缓存: {ts_code} - {latest_date}")
            # 直接返回缓存的数据 (把字符串还原回 JSON)
            score_data = json.loads(cached_report.score_json)
            return {
                "score": score_data['total_score'],
                "rating": score_data['rating'],
                "dimensions": score_data['dimensions'],
                "report": cached_report.content,
                "report_time": cached_report.created_at.strftime("%Y-%m-%d %H:%M:%S") # ✨ 新增返回报告时间
            }

        # ==========================================
        # 🚀 缓存未命中 (Cache Miss) -> 执行 AI 生成
        # ==========================================
        print(f"💨 缓存未命中，开始生成: {ts_code}...")
        # 1. 获取数据 (取最近 100 天足够分析了)
        statement = select(StockDaily).where(StockDaily.ts_code == ts_code).order_by(StockDaily.trade_date.desc()).limit(100)
        results = session.exec(statement).all()
        if not results: raise HTTPException(404, "请先同步数据")
        
        # 转正序 DataFrame
        results = results[::-1]
        df = pd.DataFrame([r.model_dump() for r in results])
        # df = pd.DataFrame([r.dict() for r in results]) # 旧版 SQLModel 用法
        
        # 获取股票名称
        basic = session.get(StockBasic, ts_code)
        stock_name = basic.name if basic else ts_code

    # 2. 计算指标 (为了获取最新状态)
    # 这里我们只为了拿最后一天的状态，所以不需要清洗所有的 NaN
    # 直接复用 TechnicalAnalysisEngine 的逻辑，但我们需要一个 Raw DataFrame 来打分
    # 为了方便，我们直接调用 calculate_indicators 拿到包含所有指标的 dict list，再转回 DF
    processed_data = TechnicalAnalysisEngine.calculate_indicators(df)
    if not processed_data: raise HTTPException(500, "指标计算失败")
    
    full_df = pd.DataFrame(processed_data) # 包含 EMA, MACD 等所有列
    
    # 3. 调用评分器 (TechnicalScorer)
    scorer = TechnicalScorer(full_df)
    score_result = scorer.analyze() # 获取 JSON 诊断单
    if not score_result: raise HTTPException(500, "评分失败")

    # ==========================================
    # 3.1 构建近期行情数据 (最近 5 天)
    # ==========================================
    recent_data = full_df.iloc[-5:].copy()
    recent_table_str = "| 日期 | 开盘 | 最高 | 最低 | 收盘 | 涨跌幅(%) | 成交量 |\n|---|---|---|---|---|---|---|\n"
    for _, row in recent_data.iterrows():
        date_str = row['trade_date']
        open_val = row['open']   # 改个名，避免和 python 内置 open 函数冲突
        high_val = row['high']
        low_val = row['low']
        close_val = row['close']
        
        pct = row.get('pct_chg', 0)
        if pct is None: pct = 0
            
        vol = row['vol']
        if vol is None: vol = 0
        
        # 修复：变量名对应正确，且 vol 使用 .0f (保留整数)
        recent_table_str += f"| {date_str} | {open_val} | {high_val} | {low_val} | {close_val} | {pct:.2f} | {vol:.0f} |\n"
    
    # ==========================================
    # 4.2 提取最新核心指标数值 (保持不变)
    # ==========================================
    last = full_df.iloc[-1]
    def get_val(key):
        val = last.get(key)
        return f"{val:.2f}" if (val is not None and isinstance(val, (int, float))) else "--"

    indicators_str = f"""
    - 均线系统: EMA5={get_val('ema5')}, EMA20={get_val('ema20')}, EMA55={get_val('ema55')}
    - MACD指标: DIF={get_val('DIF')}, DEA={get_val('DEA')}, 柱状={get_val('MACD_hist')}
    - 动能指标: RSI(12)={get_val('rsi12')}, KDJ(J)={get_val('J')}
    - 趋势强度: ADX={get_val('ADX')}
    - 资金指标: MFI={get_val('MFI')}, OBV={get_val('OBV')}, A/D={get_val('AD')}
    - 波动指标: BOLL(中轨)={get_val('BOLL_mid')}, BOLL(上轨)={get_val('BOLL_up')}, BOLL(下轨)={get_val('BOLL_dn')}
    """

    # ==========================================
    # 4. 构建 AI Prompt (提示词工程)
    # 将评分结果转换为自然语言描述，喂给 AI
    prompt = f"""
    你是一位拥有20年经验的资深华尔街量化交易员。请根据以下 A 股股票的技术面量化分析数据，撰写一份专业的分析报告。
    
    【1.股票信息】
    代码：{ts_code}
    名称：{stock_name}
    日期: {full_df.iloc[-1]['trade_date']}
    收盘价：{full_df.iloc[-1]['close']}
    
    【2.量化评分模型结果】
    - 综合得分：{score_result['total_score']} 分 (范围 -100 ~ +100)
    - 综合评级：{score_result['rating']}

    【3.近期行情数据】
    {recent_table_str}

    【4.核心技术指标】
    {indicators_str}
    
    【5.各维度详细诊断】
    1. 趋势：{score_result['dimensions']['trend']['state']} ({score_result['dimensions']['trend']['desc']})
    2. 动能：{score_result['dimensions']['momentum']['state']} ({score_result['dimensions']['momentum']['desc']})
    3. 量能：{score_result['dimensions']['volume']['state']} ({score_result['dimensions']['volume']['desc']})
    4. 形态：{score_result['dimensions']['pattern']['state']} ({score_result['dimensions']['pattern']['desc']})
    
    【6.关键技术信号】
    {', '.join(score_result['signals']) if score_result['signals'] else '无显著异常信号'}
    
    【写作指令】
    请严格按照以下 **Markdown 结构** 撰写报告，字数控制在 400 字以内：

    ### 📊 核心观点
    直接亮明多空方向，请结合全部所有指标用一句话概括当前市场情绪（如“缩量回调”、“放量突破”）。

    ### 🔍 深度解析
    1. **趋势**: 结合 EMA 均线排列(5/10/20/55)、 MACD和ADX 数值，判断当前是趋势。
    2. **动能**: 引用 RSI、KDJ、MACD 的具体数值，分析是否过热（超买）或动能衰竭（背离）。
    3. **量能**: 结合 OBV、MFI、A/D 指标及成交量变化，分析主力资金是进场还是出逃。
    4. **形态分析**: 基于 K 线形态(如吞没、影线)和波浪结构(HH/HL)，判断多空博弈结果。
    5. **支撑阻力**: **非常重要**。请利用 BOLL 轨道（上轨/中轨/下轨）和 EMA 均线价格，明确指出下方的关键支撑位和上方的压力位。

    ### 💡 操作建议
    基于得分和上述分析，分别对持仓者和空仓者给出具体的交易策略。

    ### ⚠️ 风险提示
    如果动能过高(RSI>80)或出现背离信号，请务必提示风险。

    ###重要声明
    本报告基于历史数据和技术分析，不构成投资建议。市场有风险，投资需谨慎。

    """


    try:
        # 5. 调用 DeepSeek API
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是一个专业的金融分析助手，擅长技术分析和量化交易。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2, # 低温度，保持客观冷静
            stream=False,
            timeout=60.0  # ✨ 新增：给 AI 60秒的时间思考，防止超时报错
        )
        ai_content = response.choices[0].message.content
        
        # ==========================================
        # 💾 写入缓存 (Save to Cache)
        # ==========================================
        # 把 AI 写好的文章存进数据库，下次直接用
        with Session(engine) as session:
            # 再次检查防止并发写入 (可选，简单起见直接存)
            new_cache = AIReportCache(
                ts_code=ts_code,
                report_date=latest_date,
                content=ai_content,
                score_json=json.dumps(score_result) # 把评分字典转成字符串存起来
            )
            session.add(new_cache)
            session.commit()
            print(f"💾 报告已缓存: {ts_code} - {latest_date}")
            
            # 在这里获取当前时间
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 6. 返回结果给前端
        return {
            "score": score_result['total_score'],
            "rating": score_result['rating'],
            "dimensions": score_result['dimensions'],
            "report": ai_content,
            "report_time": now_str # ✨ 新增返回报告时间
        }

    except Exception as e:
        print(f"AI Error: {e}")
        # 降级处理：如果 AI 挂了，至少返回评分
        return {
            "score": score_result['total_score'],
            "rating": score_result['rating'],
            "dimensions": score_result['dimensions'],
            "report": "⚠️ AI 服务暂时不可用，请参考上方量化评分数据。"
        }