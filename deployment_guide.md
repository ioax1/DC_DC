# DC-DC 智能优化项目服务器部署指南 (Ubuntu 22.04 + Python 3.13)

恭喜你完成了服务器的初步准备！既然你已经有了 Ubuntu 22.04 服务器并安装好了 Python 3.13，接下来我们就一步步把项目跑起来，让评委能够直接通过外网访问你的网站。

以下操作全部在你的服务器终端（可通过 SSH 连接，如 `ssh root@你的服务器IP`）按顺序执行。

---

## 步骤 1：部署前的系统更新与准备
首先更新系统并安装一些必备的环境和工具（Git、Nginx）。
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y build-essential libssl-dev libffi-dev python3.13-dev python3.13-venv git nginx
```

## 步骤 2：上传项目代码到服务器
有很多方式能把你本地的 `buck&boost` 项目上传到服务器端：
1. **(推荐) 使用 Git**：把本地代码 push 到 GitHub/Gitee，然后在服务器上通过 `git clone` 拉取，比如放到 `/var/www/dcdc-project` 目录下。
2. **使用 SCP / Xftp 等工具**：直接将你本地的项目文件夹打包成 zip，传到服务器解压到 `/var/www/dcdc-project`（或者你习惯的其它目录如 `/home/ubuntu/dcdc-project`）。

*假设你的代码此刻放置在服务器的 `/var/www/dcdc_project` 目录下。*

```bash
# 进入项目目录
cd /var/www/dcdc_project
```

## 步骤 3：创建 Python 虚拟环境并安装依赖
隔离项目环境可以避免以后组件之间发生冲突。基于你装好的 Python 3.13：
```bash
# 创建名为 venv 的虚拟环境
python3.13 -m venv venv

# 激活虚拟环境 (激活后终端前缀会有 (venv) 字样)
source venv/bin/activate

# 升级 pip
pip install --upgrade pip

# 安装项目所需的依赖包
pip install -r requirements.txt

# 安装 Gunicorn (专用于生产环境跑 Flask 应用的高性能网关)
pip install gunicorn
```

## 步骤 4：通过 Gunicorn 尝试运行项目
先用 Gunicorn 在后台运行一下，看看能不能跑通：
```bash
# 激活环境（如果在上一步已经激活就不用再执行了）
# source venv/bin/activate

# 注意这里的 app:app，第一个 app 代表 app.py，第二个 app 代表你代码里实例化的 app = Flask(__name__)
# -w 4 表示使用 4 个工作进程，-b 0.0.0.0:8888 绑定所有的 IP 地址和 8888 端口
gunicorn -w 4 -b 0.0.0.0:8888 app:app
```
启动如果没有报错，在浏览器输入 `http://你的公网IP:8888` 看看能否访问。如果看得到，那就离成功只差一步了！
**(测试完后按 `Ctrl + C` 退出 Gunicorn)**

## 步骤 5：使用 Systemd 守护进程 (实现后台长驻及开机自启)
我们不能一直开着终端跑应用，我们要把它配置成系统服务，挂机也能正常工作。
创建一个 systemd 服务文件：
```bash
sudo nano /etc/systemd/system/dcdc_project.service
```
复制以下内容粘贴进去（注意替换 `User` 和路径为你自己的实际路径。一般如果你用 root 就是 root，如果是 ubuntu 就是 ubuntu）：
```ini
[Unit]
Description=Gunicorn instance to serve DCDC Project
After=network.target

[Service]
User=root
Group=www-data
WorkingDirectory=/var/www/dcdc_project
Environment="PATH=/var/www/dcdc_project/venv/bin"
ExecStart=/var/www/dcdc_project/venv/bin/gunicorn -w 4 -b 127.0.0.0:8888 app:app

[Install]
WantedBy=multi-user.target
```
保存并退出（按 `Ctrl + O`，回车，再 `Ctrl + X`）。然后启动服务并设置开机自启：
```bash
# 重新加载配置
sudo systemctl daemon-reload
# 启动你的应用
sudo systemctl start dcdc_project
# 配置开机自启动
sudo systemctl enable dcdc_project
# 查看状态是否正常运行 (显示绿色 active (running) 即正常)
sudo systemctl status dcdc_project
```

## 步骤 6：配置 Nginx 作为反向代理（监听 80 端口）
评委访问的时候直接打 IP 就可以了，Nginx 会将 80 的流量转发给我们的 8888 端口。
新建 Nginx 配置文件：
```bash
sudo nano /etc/nginx/sites-available/dcdc_project
```
填入以下内容：
```nginx
server {
    listen 80;
    server_name _; 

    location / {
        proxy_pass http://127.0.0.1:8888;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_addrs;
    }
}
```
保存并退出。然后启用这部配置、禁止默认配置，并重启 Nginx：
```bash
# 创建软连接以启用
sudo ln -s /etc/nginx/sites-available/dcdc_project /etc/nginx/sites-enabled
# (可选) 移除默认页面
sudo rm /etc/nginx/sites-enabled/default
# 测试 Nginx 配置是否有格式错误
sudo nginx -t
# 重启 Nginx
sudo systemctl restart nginx
```

## 步骤 7：开放服务器防火墙与端口
如果你在腾讯云/阿里云/华为云等买的服务器，**一定要在云平台的控制台找到“安全组”或“防火墙”**：
添加“**入方向规则**”：开放 **TCP 80** 端口。

如果服务器内部还有 UFW 防火墙开启，也可以执行：
```bash
sudo ufw allow 'Nginx Full'
```

---
🎉 **完成！**
现在你可以直接在浏览器输入 **你的服务器公网IP** 即可看到咱们这个酷炫的“智能 DC-DC 变换器多模态设计分析系统”。在参加计算机设计大赛的时候，你只要向评委报出这个 IP（或者你如果买了个域名的话，配置在刚才 Nginx 的 `server_name` 里），项目就能直接访问使用了！

祝你国奖答辩顺利！如果有哪个步骤在你的服务器上报错了，把错误信息丢给我，我继续帮你分析。
