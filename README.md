# 智能设计 ·  智能设计平台



本项目是一个基于 Flask 的 DC-DC  变换器参数设计与多目标优化平台，融合了 AI 智能体、大模型交互和全二维/三维可视化分析。

## 🌐 在线体验 (Live Demo)
**官方演示地址**：[http://47.104.173.7](http://47.104.173.7) （部署于阿里云/服务器环境）

### 核心亮点：

- DC/DC 参数输入与解析分析
- 效率、纹波、占空比、电感、电容、温升估计
- 已有 ML 优化结果读取与可视化展示
- 帕累托前沿图、参数灵敏度分析图联动展示
- 中文智能分析助手（优先接入阿里千问/DeepSeek，失败时自动回退本地伪装）
- 基础注册 / 登录能力（优先 MySQL，无法连接时回退 SQLite，便于本地测试）

## 目录说明

- `app.py`：Flask 主入口
- `src_core/`：核心服务、AI 适配与认证模块
- `templates/`：中文页面模板
- `static/`：前端样式与交互脚本
- `results/`：优化结果 JSON
- `figures/`：分析图表图片资源

## 运行环境

- Python 3.11+
- Windows / Linux / macOS 均可

## 快速启动

```powershell
pip install -r requirements.txt
python app.py
```

启动后访问：

- 首页：`http://127.0.0.1:8888/`
- 用户手册：`http://127.0.0.1:8888/manual`
- 网站介绍：`http://127.0.0.1:8888/about`

## 智能模型配置

默认模型：`qwen3.5-plus`

可通过环境变量覆盖：

```powershell
$env:QWEN_API_KEY="你的Key"
$env:QWEN_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:QWEN_MODEL="qwen3.5-plus"
python app.py
```

如果接口不可用，系统会自动回退到本地中文伪装推理模式，方便演示与本地开发。

## 数据库说明

系统优先尝试连接 MySQL（需安装并配置 `PyMySQL`），若不可用则自动回退到本地 SQLite：

- SQLite 文件位置：`data/local_users.db`

可通过环境变量设置 MySQL：

```powershell
$env:MYSQL_HOST="127.0.0.1"
$env:MYSQL_PORT="3306"
$env:MYSQL_USER="root"
$env:MYSQL_PASSWORD="你的密码"
$env:MYSQL_DATABASE="buckboost_ai"
python app.py
```

## 冒烟测试

```powershell
python smoke_test_web.py
python test_core.py
```

