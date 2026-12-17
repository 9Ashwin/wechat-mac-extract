# WeChat Mac Extract

Mac 微信聊天记录解密与查询工具。从运行中的微信进程提取 SQLCipher 密钥，解密本地数据库，并通过 MCP Server 在 Claude Code 中直接查询聊天记录。

## 文件说明

| 文件 | 说明 |
|---|---|
| `find_all_keys_macos.c` | macOS 内存密钥扫描器（C，Mach VM API） |
| `decrypt_db.py` | 全量解密微信数据库 |
| `mcp_server.py` | MCP Server，接入 Claude Code 查询微信数据 |
| `decode_image.py` | 微信图片 .dat 文件解密模块 |
| `config.py` | 配置加载器（自动检测数据目录） |
| `key_utils.py` | 密钥查找工具 |
| `config.example.json` | 配置文件模板 |

## 快速开始

详见 [Mac 配置流程指南](docs/mac-setup-guide.md)

```bash
# 1. 安装依赖
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 2. 编译密钥扫描器
/usr/bin/cc -O2 -o find_all_keys_macos find_all_keys_macos.c -framework Foundation

# 3. 重签名微信 + 提取密钥
sudo codesign --force --deep --sign - /Applications/WeChat.app
sudo ./find_all_keys_macos

# 4. 解密数据库
python decrypt_db.py

# 5. 注册 MCP Server（用于 Claude Code 查询）
claude mcp add wechat -- $(pwd)/venv/bin/python $(pwd)/mcp_server.py
```

## 使用方式

详见 [使用指南](docs/usage-guide.md)

解密后的数据库在 `decrypted/` 目录下，可以用任意 SQLite 工具查看。

## 原理

微信 4.x 使用 SQLCipher 4 加密本地数据库。密钥在进程内存中以 `x'<64hex_key><32hex_salt>'` 格式缓存，通过 Mach VM API 扫描进程内存可提取。每个数据库有独立的 salt 和 enc_key。

## 参考

本项目派生自 [wechat-automation-local](https://github.com/lewis-liu-web/wechat-automation-local)(MIT License),提取了 macOS 解密流程作为独立工具。

## 许可

MIT，见 [LICENSE](LICENSE)。

## 免责声明

本工具仅用于解密自己的微信数据，请遵守相关法律法规。
