## 阿瓦隆线上裁判 H5

本项目用于在局域网环境下提供「阿瓦隆」线下熟人局的线上裁判辅助。

### 目录

- `backend/`：FastAPI 后端（HTTP）
- `frontend/`：纯 H5 前端（HTML/CSS/JS）
- `docs/`：规格、规则、任务计划、测试清单

### 本地运行

1. 安装 Python 3.11+，进入 `backend/` 安装依赖：

```bash
cd backend
pip install -r requirements.txt
```

2. 启动后端（默认 `0.0.0.0:8000`）：

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

或 Windows 下双击 `backend/start.bat` 启动。

3. 浏览器打开：
- 前端：`http://localhost:8000/`
- 健康检查：`http://localhost:8000/ping`

### 局域网部署（T11.1）

- 启动后，局域网内设备访问：`http://<本机IP>:8000/`
- 查看本机 IP：Windows `ipconfig`，macOS/Linux `ifconfig` 或 `ip addr`

### 局域网无法访问？常见原因

**1. Windows 防火墙拦截**

以**管理员身份**打开 PowerShell 或 CMD，执行：

```powershell
netsh advfirewall firewall add rule name="Avalon H5 8000" dir=in action=allow protocol=TCP localport=8000
```

或：控制面板 → Windows Defender 防火墙 → 高级设置 → 入站规则 → 新建规则 → 端口 → TCP 8000 → 允许连接。

**2. 确认本机 IP**

- 运行 `ipconfig`，使用「以太网」或「WLAN」的 IPv4 地址（如 `192.168.1.100`）
- 手机和电脑需在同一 Wi-Fi 下

**3. 确认服务已监听**

- 本机浏览器能访问 `http://localhost:8000/` 即表示服务正常
- 若仍无法访问，可临时关闭防火墙测试（不推荐长期关闭）

**4. 路由器 AP 隔离**

- 部分路由器开启「AP 隔离 / 客户端隔离」会阻止设备互访
- 在路由器管理页面检查并关闭该功能

**5. 网络一致性**

- 手机和电脑需在同一 Wi-Fi（同一网段，如 192.168.1.x）
- 手机勿使用移动数据

---

### ngrok 内网穿透（局域网无法访问时使用）

当局域网无法访问时，可用 **ngrok** 生成公网链接，手机用流量或任意 Wi-Fi 均可访问。

#### 首次配置

1. **下载 ngrok**：https://ngrok.com/download → 选择 Windows 版，解压到 `backend/` 目录
2. **注册并获取 token**：https://dashboard.ngrok.com/get-started/your-authtoken
3. **配置 token**（在 `backend/` 目录运行，ngrok.exe 需在同一目录）：
   ```bash
   ngrok config add-authtoken 38yQ56FUGV8XSZOJXUm9ok0snxw_sHzy149ZjEVrSgNFua3t
   ```

#### 启动方式

**方式一：命令行**

1. 启动后端：双击 `backend/start.bat`，保持窗口运行
2. 新开一个命令行，进入 `backend/` 目录，执行：
   ```bash
   ngrok http 8000
   ```
3. 终端会显示公网链接（如 `https://xxxx.ngrok-free.app`），复制后用手机浏览器打开

**方式二：使用 ngrok-start.bat**

1. 将 `ngrok.exe` 放到 `backend/` 目录（与 `ngrok-start.bat` 同目录），或确保 ngrok 已加入系统 PATH
2. 启动后端：双击 `backend/start.bat`，保持窗口运行
3. 双击 `backend/ngrok-start.bat` 启动 ngrok
4. 复制生成的公网链接，用手机浏览器打开

> 免费版即可使用，手机无需与电脑同一网络。

### 测试

- 测试清单见 `docs/test-checklist.md`（刷新/断线恢复、功能完整性、多设备测试）

