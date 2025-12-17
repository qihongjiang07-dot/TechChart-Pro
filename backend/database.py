from sqlmodel import SQLModel, create_engine, Session
import os

# 1. 获取当前文件(database.py)所在的绝对路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 2. 强制指定数据存在 backend/data 目录下
DATA_DIR = os.path.join(BASE_DIR, "data")

# 如果 data 文件夹不存在，自动创建一个
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

# 3. 拼接数据库文件的完整绝对路径
sqlite_file_name = os.path.join(DATA_DIR, "database.db")
sqlite_url = f"sqlite:///{sqlite_file_name}"

# 打印一下路径，让你启动时一眼就能看到数据存哪儿了
print(f"💾 数据库文件路径: {sqlite_file_name}")

connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, connect_args=connect_args)