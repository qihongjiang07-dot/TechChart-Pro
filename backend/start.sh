#!/bin/bash
# TechChartPro 后端启动脚本

# 进入项目目录
cd /home/ivan/projects/techchart-pro/backend

# 激活虚拟环境
source .venv/bin/activate

# 启动 uvicorn 服务器
# 绑定到 Tailscale IP 100.84.99.3，端口 3703（3702 用于 PostgreSQL）
uvicorn main:app --host 100.84.99.3 --port 3703
