# 远程访问本地 Mac MCP Server 教程

> 目标：让服务器上的 AI 通过网络访问运行在你 Mac 上的 WeChat MCP Server（`localhost:8000`）

## 背景

- **本地 Mac**：运行 `mcp_server.py`，监听 `0.0.0.0:8000`，使用 Streamable HTTP 传输
- **远程服务器**：需要连接 `http://<你的Mac地址>:8000/mcp` 来调用 MCP 工具
- **核心问题**：Mac 在家庭/公司内网，服务器无法直接访问

---

## 方案一：frp 内网穿透（推荐，国内最常用）

### 1. 服务器端（frps）

```bash
# 下载 frp（服务端和客户端版本要一致）
wget https://github.com/fatedier/frp/releases/download/v0.61.0/frp_0.61.0_linux_amd64.tar.gz
tar -xzf frp_0.61.0_linux_amd64.tar.gz
cd frp_0.61.0_linux_amd64
```

编辑 `frps.toml`：

```toml
bindPort = 7000
# 服务端 Dashboard（可选）
webServer.addr = "0.0.0.0"
webServer.port = 7500
webServer.user = "admin"
webServer.password = "your_password"
```

启动：

```bash
./frps -c frps.toml
```

### 2. Mac 端（frpc）

```bash
# 下载 frp macOS 版本
curl -LO https://github.com/fatedier/frp/releases/download/v0.61.0/frp_0.61.0_darwin_arm64.tar.gz
tar -xzf frp_0.61.0_darwin_arm64.tar.gz
cd frp_0.61.0_darwin_arm64
```

编辑 `frpc.toml`：

```toml
serverAddr = "你的服务器IP"
serverPort = 7000

[[proxies]]
name = "wechat-mcp"
type = "tcp"
localIP = "127.0.0.1"
localPort = 8000
remotePort = 8000
```

启动：

```bash
./frpc -c frpc.toml
```

### 3. 服务器端连接 MCP

服务器上的 AI 配置 MCP 连接：

```json
{
  "mcpServers": {
    "wechat-mac": {
      "type": "streamableHttp",
      "url": "http://127.0.0.1:8000/mcp"
    }
  }
}
```

---

## 方案二：SSH 反向隧道（无需额外软件）

### 1. Mac 上建立隧道

```bash
# -R 远程端口:本地地址:本地端口
# 把服务器的 8000 端口转发到本地的 8000
ssh -R 8000:127.0.0.1:8000 -N -o ServerAliveInterval=60 user@你的服务器IP
```

### 2. 服务器端配置

服务器需要允许绑定外部端口（如果报错 `bind: Address already in use`）：

```bash
# 在服务器 /etc/ssh/sshd_config 中添加：
GatewayPorts yes
# 然后重启 sshd: systemctl restart sshd
```

### 3. 持久化隧道（Mac 端）

创建 `~/Library/LaunchAgents/com.wechat.mcp-tunnel.plist`：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.wechat.mcp-tunnel</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/ssh</string>
        <string>-R</string>
        <string>8000:127.0.0.1:8000</string>
        <string>-N</string>
        <string>-o</string>
        <string>ServerAliveInterval=60</string>
        <string>-o</string>
        <string>ExitOnForwardFailure=yes</string>
        <string>user@你的服务器IP</string>
    </array>
    <key>KeepAlive</key>
    <true/>
    <key>RunAtLoad</key>
    <true/>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.wechat.mcp-tunnel.plist
```

### 4. 服务器端连接

同方案一，MCP 连接 `http://127.0.0.1:8000/mcp`

---

## 方案三：Cloudflare Tunnel（免费，无需公网 IP）

### 1. Mac 上安装 cloudflared

```bash
brew install cloudflared
```

### 2. 创建隧道

```bash
cloudflared tunnel create wechat-mcp
```

### 3. 配置隧道

编辑 `~/.cloudflared/config.yml`：

```yaml
tunnel: <tunnel-id>
credentials-file: /Users/你的用户名/.cloudflared/<tunnel-id>.json

ingress:
  - hostname: wechat-mcp.your-domain.com
    service: http://localhost:8000
  - service: http_status:404
```

### 4. 启动

```bash
cloudflared tunnel run wechat-mcp
```

### 5. 服务器端连接

```json
{
  "mcpServers": {
    "wechat-mac": {
      "type": "streamableHttp",
      "url": "https://wechat-mcp.your-domain.com/mcp"
    }
  }
}
```

---

## 方案四：Tailscale Funnel（最简单，但需要 Tailscale）

```bash
# Mac 上
tailscale funnel 8000
```

服务器加入同一 tailnet 后直接访问 `http://<mac-tailscale-ip>:8000/mcp`

---

## 方案对比

| 方案 | 难度 | 延迟 | 依赖 | 适用场景 |
|------|------|------|------|----------|
| **frp** | ⭐⭐ | 低 | frp 二进制 | 有公网服务器，国内首选 |
| **SSH 隧道** | ⭐ | 最低 | 仅 SSH | 已有 SSH 访问，快速测试 |
| **Cloudflare** | ⭐⭐⭐ | 中 | cloudflared + 域名 | 无公网 IP，免费 |
| **Tailscale** | ⭐ | 低 | Tailscale | 已用 Tailscale 组网 |

---

## 安全提醒

1. **MCP 端口不要直接暴露到公网**——MCP 协议没有认证层，任何人连上就能读取你的微信数据
2. 推荐做法：
   - 用 frp/SSH 隧道时，服务器端 MCP 只监听 `127.0.0.1`
   - 用 Cloudflare Tunnel 时加一层 Access/Zero Trust 认证
   - 至少加一层防火墙规则限制来源 IP
3. SSH 隧道方案建议配置 key 登录，避免密码泄露

---

## 验证连接

```bash
# 在服务器上测试
curl -X POST http://127.0.0.1:8000/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

如果返回工具列表，说明连接成功。