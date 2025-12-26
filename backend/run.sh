#!/bin/bash
# 后台启动脚本
cd /home/ivan/projects/techchart-pro/backend
source .venv/bin/activate
TS_IP=$(tailscale ip -4 | head -n1)
nohup uvicorn main:app --host ${TS_IP} --port 3701 > ~/techchart-backend.log 2>&1 &
echo "后端服务已启动，PID: $!"
echo "日志文件: ~/techchart-backend.log"
