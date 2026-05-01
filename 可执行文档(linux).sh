#!/bin/bash
echo "======================================================="
echo "     DC/DC 智能设计平台 - Linux/Ubuntu 快速启动脚本"
echo "======================================================="
echo ""

# 1. 检查 Python3
echo "[1/3] 检查 Python3 环境..."
if ! command -v python3 &> /dev/null; then
    echo "[错误] 未检测到 python3，请先安装 Python 3.11+"
    exit 1
fi

# 2. 检查 requirements
echo "[2/3] 安装依赖包..."
pip3 install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 3. 启动 Gunicorn
echo "[3/3] 启动 Web 服务 (默认端口 8888)..."
echo "官方线上演示地址：http://47.104.173.7"
echo "你可以通过 http://服务器IP:8888 访问本服务器部署的服务"
echo "-------------------------------------------------------"
echo "使用 Gunicorn 在后台持久化运行服务 (日志输出到 gunicorn.log)..."
nohup gunicorn --chdir "$(pwd)" -w 2 -b 0.0.0.0:8888 app:app > gunicorn.log 2>&1 &

echo "启动成功！任务已在后台运行。"
echo "若要查看运行日志，请输入: tail -f gunicorn.log"
echo "若要停止服务，请输入: pkill gunicorn"
