#!/usr/bin/env python3
"""测试数据库连接并创建表结构"""

from sqlmodel import SQLModel
from database import engine
from models import StockDaily, StockBasic, Watchlist, AIReportCache

def test_connection():
    """测试数据库连接"""
    print("=" * 50)
    print("🔍 测试数据库连接...")
    print("=" * 50)

    try:
        # 测试连接
        with engine.connect() as conn:
            print("✅ 数据库连接成功！")

        # 创建所有表
        print("\n📋 创建数据库表结构...")
        SQLModel.metadata.create_all(engine)
        print("✅ 数据库表创建成功！")

        # 显示已创建的表
        print("\n📊 已创建的表:")
        for table in SQLModel.metadata.sorted_tables:
            print(f"  - {table.name}")

        print("\n" + "=" * 50)
        print("✨ 数据库配置完成！")
        print("=" * 50)

    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return False

    return True

if __name__ == "__main__":
    test_connection()
