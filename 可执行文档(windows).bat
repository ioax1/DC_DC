@echo off
chcp 65001 >nul
echo =======================================================
echo      DC/DC 智能设计平台 - Windows 快速启动脚本
echo =======================================================
echo.

echo [1/3] 检查 Python 环境...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未检测到 Python，请确保已安装 Python 并添加到 PATH 环境变量中。
    pause
    exit /b
)

echo [2/3] 安装/更新依赖包...
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if %errorlevel% neq 0 (
    echo [警告] 依赖包安装可能出现问题，请检查网络或 requirements.txt 是否存在。
)

echo [3/3] 启动 Flask Web 服务...
echo -------------------------------------------------------
echo 官方线上演示地址：http://47.104.173.7
echo 请在浏览器中访问本地服务: http://127.0.0.1:8888
echo -------------------------------------------------------
python app.py

pause
