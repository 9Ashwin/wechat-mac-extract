# 远程连接本地微信 MCP 配置指南

## 架构

```
远程服务器 (Claude Code) --Tailscale--> 本地 Mac (MCP Server + 微信数据)
```

本地 Mac 运行 WeChat MCP Server（HTTP 模式），通过 Tailscale Serve 暴露给远程服务器。

## 远程服务器操作步骤

### 1. 安装 Tailscale

```bash
# Linux
curl -fsSL https://tailscale.com/install.sh | sh
```

### 2. 启动并登录

```bash
sudo tailscale up
```

浏览器打开链接，登录**和本地 Mac 同一个 Tailscale 账号**。

### 3. 验证网络连通

```bash
tailscale ping <mac-hostname>
```

### 4. 注册 MCP Server 到 Claude Code

```bash
claude mcp add wechat --url https://<mac-hostname>.tail<random>.ts.net/mcp
```

### 5. 验证

在 Claude Code 里试一下：

```
wechat 搜下我最新的微信消息
```

---

## 本地 Mac 侧（已配置）

MCP Server 通过 launchd 守护进程自动运行：

```bash
# 查看状态
launchctl list | grep wechat
# 看日志
tail -f /Users/<user>/go/src/hyx/seat/wechat-mac-extract/logs/mcp-stderr.log
```

Tailscale Serve 隧道（后台运行）：

```bash
tailscale serve --bg 8000
# 查看状态
tailscale serve status
```
