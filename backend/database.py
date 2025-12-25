from sqlmodel import SQLModel, create_engine, Session
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 获取数据库 URL (优先使用环境变量，回退到 SQLite)
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
    # 使用 PostgreSQL
    print(f"💾 使用 PostgreSQL 数据库: {DATABASE_URL.split('@')[1]}")
    engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
else:
    # 回退到 SQLite (用于本地开发)
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, "data")

    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

    sqlite_file_name = os.path.join(DATA_DIR, "database.db")
    sqlite_url = f"sqlite:///{sqlite_file_name}"
    print(f"💾 使用 SQLite 数据库: {sqlite_file_name}")

    connect_args = {"check_same_thread": False}
    engine = create_engine(sqlite_url, connect_args=connect_args)