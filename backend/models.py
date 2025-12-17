from typing import Optional
from datetime import datetime
from sqlmodel import Field, SQLModel

# 1. K线数据表 (核心数据)
class StockDaily(SQLModel, table=True):
    class Config:
        extra = "ignore" # 忽略 Tushare 多余的字段
    
    # 联合主键：代码+日期
    ts_code: str = Field(primary_key=True, description="股票代码")
    trade_date: str = Field(primary_key=True, description="交易日期")
    
    open: Optional[float] = Field(default=None)
    high: Optional[float] = Field(default=None)
    low: Optional[float] = Field(default=None)
    close: Optional[float] = Field(default=None)
    pre_close: Optional[float] = Field(default=None)
    change: Optional[float] = Field(default=None)
    pct_chg: Optional[float] = Field(default=None)
    vol: Optional[float] = Field(default=None)
    amount: Optional[float] = Field(default=None)

# 2. 股票基础信息表 (用于右上角搜索)
class StockBasic(SQLModel, table=True):
    ts_code: str = Field(primary_key=True)
    symbol: str = Field(description="股票代码")
    name: str = Field(description="股票名称")
    area: Optional[str] = Field(default=None)
    industry: Optional[str] = Field(default=None)

# 3. 自选股表 (用于左侧列表)
class Watchlist(SQLModel, table=True):
    ts_code: str = Field(primary_key=True)
    symbol: str = Field()
    name: str = Field()
    # 自动记录加入时间，用于排序
    added_at: datetime = Field(default_factory=datetime.now)

# ✨ 4. 新增：AI 报告缓存表
class AIReportCache(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    ts_code: str = Field(index=True) # 加索引，查得快
    report_date: str                 # 绑定行情日期 (例如 20251124)
    content: str                     # AI 生成的 Markdown 全文
    score_json: str                  # 评分结果 (存成 JSON 字符串)
    created_at: datetime = Field(default_factory=datetime.now)