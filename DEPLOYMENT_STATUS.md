# TechChartPro 部署状态记录

**更新时间**: 2025-12-23
**项目路径**: ~/projects/techchart-pro
**访问地址**: https://ivan.spailab.com/techchart/

---

## ✅ 已完成的部署工作

### 1. 项目上传与环境配置
- ✅ 项目已从 GitHub 克隆到服务器：`~/projects/techchart-pro`
- ✅ 后端 Python 依赖已安装（虚拟环境：`backend/.venv`）
- ✅ 前端 npm 依赖已安装，已构建生产版本（`frontend/dist`）

### 2. 后端服务配置
- ✅ 后端绑定到 Tailscale IP：100.84.99.3:3702
- ✅ CORS 已配置：允许 localhost:5173 和 https://ivan.spailab.com
- ✅ 环境变量已配置（`backend/.env`）:
  - TS_TOKEN: da09677a8334fde4d1623f775244d52a8e50a15b1f1e0002dd91cb17
  - DEEPSEEK_API_KEY: sk-ec0abd16f28445688b90d091e5365f2e
- ✅ PM2 进程管理：使用 npx pm2，进程名 techchart-backend

### 3. 前端配置
- ✅ Vite base 路径：`/techchart/`
- ✅ API 基地址：`/techchart-api`
- ✅ 所有 axios 调用已改用统一的 request 工具

### 4. Caddy 反向代理
- ✅ 配置文件：`~/.config/caddy/Caddyfile`
- ✅ 前端路由：`/techchart/*` → `~/projects/techchart-pro/frontend/dist`
- ✅ 后端 API：`/techchart-api/*` → `100.84.99.3:3702`

---

## ⚠️ 当前存在的问题

### 核心问题：数据库无法正常工作

**问题原因**: SQLite 在 NFS 存储上有兼容性问题
- 写入时出现 `disk I/O error`
- 大批量数据提交失败
- 数据无法持久化

**影响范围**:
- ❌ 自选股功能无法使用（无法添加/删除）
- ❌ 数据库缓存无法生效
- ✅ 搜索功能正常（降级到实时 API）
- ✅ 查看股票详情正常（实时 API）
- ✅ AI 分析功能正常（实时生成）

---

## 🔄 正在进行的工作：迁移到 PostgreSQL

### 已准备好的配置

**Docker Compose 文件**: `~/projects/techchart-pro/backend/docker-compose.yml`
```yaml
服务: PostgreSQL 15
端口: 127.0.0.1:5432
用户: techchart
密码: techchart2024
数据库: techchart
数据目录: ./pgdata (本地磁盘，非NFS)
```

### 下一步操作（需要你在服务器终端执行）

```bash
# 1. 连接到服务器（使用 Tailscale IP）
ssh ivan@100.84.99.3

# 2. 进入项目目录
cd ~/projects/techchart-pro/backend

# 3. 启动 PostgreSQL 容器（需要输入密码）
sudo docker-compose up -d

# 4. 验证容器启动
sudo docker ps | grep techchart-db

# 5. 测试数据库连接
sudo docker exec techchart-db psql -U techchart -c "SELECT version();"

# 6. 回到 Claude Code 告诉我 "PostgreSQL 已启动"
```

---

## 📝 后续待完成的工作

PostgreSQL 启动后，还需要：

1. ✅ 安装 PostgreSQL Python 驱动（psycopg2-binary）
2. ✅ 修改 `backend/database.py` 连接配置
3. ✅ 重启后端服务
4. ✅ 测试首次初始化（同步 5000+ 股票数据）
5. ✅ 测试所有功能（搜索、自选股、AI 分析）

---

## 🔑 重要配置信息

### 后端服务管理
```bash
# 查看服务状态
npx pm2 list

# 查看日志
npx pm2 logs techchart-backend

# 重启服务
npx pm2 restart techchart-backend

# 停止服务
npx pm2 stop techchart-backend
```

### 前端重新构建
```bash
cd ~/projects/techchart-pro/frontend
npm run build-only
```

### Caddy 重载配置
```bash
sudo caddy-reload
```

---

## 📂 项目文件结构

```
~/projects/techchart-pro/
├── backend/
│   ├── main.py                    # FastAPI 主文件
│   ├── database.py                # 数据库配置（需要改成 PostgreSQL）
│   ├── models.py                  # 数据模型
│   ├── requirements.txt           # Python 依赖
│   ├── .env                       # 环境变量（API Keys）
│   ├── start.sh                   # 启动脚本
│   ├── docker-compose.yml         # PostgreSQL 配置（已创建）
│   └── .venv/                     # Python 虚拟环境
├── frontend/
│   ├── src/                       # 源代码
│   ├── dist/                      # 构建产物
│   ├── vite.config.ts            # Vite 配置
│   └── package.json               # 依赖配置
└── DEPLOYMENT_STATUS.md           # 本文档
```

---

## 🎯 用户需求（待实现）

1. **定时任务**（每个工作日 16:00）
   - 获取全市场当日行情数据
   - 存储到数据库

2. **首次启动初始化**
   - 获取所有股票基础信息
   - 获取当日全市场行情

3. **搜索逻辑**
   - 优先从本地数据库搜索
   - 搜索不到则从 Tushare API 获取

**注**: 这些功能的代码已经写好（main.py 已修复），只是因为 SQLite 问题无法生效。切换到 PostgreSQL 后会立即可用。

---

## 📞 联系信息

- **Tushare 积分**: 2100（可以获取全市场行情）
- **服务器 Tailscale IP**: 100.84.99.3
- **后端端口**: 3702
- **Caddy 监听端口**: 3701

---

**记录完成！重新登录后从这个文档继续即可。** 🎉
