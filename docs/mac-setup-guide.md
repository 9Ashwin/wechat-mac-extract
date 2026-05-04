# Mac 微信聊天记录获取配置流程

## 环境信息

| 项目 | 说明 |
|---|---|
| 项目路径 | `wechat-decrypt/` |
| 微信数据目录 | `~/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/<wxid>/db_storage` |
| 微信进程名 | `WeChat` |

## 前置条件

```bash
# Xcode Command Line Tools
xcode-select --install

# Python 3.10+ 虚拟环境
cd wechat-decrypt
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

由于 macOS Homebrew 管理的 Python 禁止直接 pip 安装，需要先创建虚拟环境。

## 步骤

### 1. 编译密钥扫描器

```bash
cd wechat-decrypt
/usr/bin/cc -O2 -o find_all_keys_macos find_all_keys_macos.c -framework Foundation
```

> 注意：如果 `cc` 被 Claude Code CLI 别名覆盖，需使用 `/usr/bin/cc` 完整路径。

### 2. 重签名微信（允许读取进程内存）

```bash
sudo codesign --force --deep --sign - /Applications/WeChat.app
```

微信 App Store 版本自带 Hardened Runtime，会阻止 `task_for_pid()` 读取进程内存。ad-hoc 重签名后解除限制。每次微信升级后需重新执行。

### 3. 提取加密密钥

```bash
sudo ./find_all_keys_macos
```

扫描微信进程内存，通过 `x'<64hex_key><32hex_salt>'` 模式匹配提取 SQLCipher 密钥，输出 `all_keys.json`。

### 4. 配置 config.json

```json
{
    "db_dir": "/Users/<user>/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/<wxid>/db_storage",
    "keys_file": "all_keys.json",
    "decrypted_dir": "decrypted",
    "decoded_image_dir": "decoded_images",
    "wechat_process": "WeChat"
}
```

微信数据目录 `<wxid>` 可到 `~/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/` 下查看。

### 5. 解密数据库

```bash
cd wechat-decrypt
source venv/bin/activate
python decrypt_db.py
```

解密后的数据库存放在 `decrypted/` 目录，主要文件：

| 文件 | 内容 |
|---|---|
| `message/message_*.db` | 聊天记录 |
| `contact/contact.db` | 联系人 |
| `session/session.db` | 会话列表 |

### 6. 注册 MCP Server（可选，用于 Claude Code 查询）

```bash
claude mcp add wechat -- <venv路径>/python <项目路径>/mcp_server.py
```

注册后可在 Claude Code 中直接查询微信消息、联系人、会话等数据。
