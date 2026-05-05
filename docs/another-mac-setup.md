# 另一台 Mac 配置 Tailscale + WeChat MCP

## 1. Tailscale

```bash
brew install tailscale
sudo tailscaled install-system-daemon
sudo tailscale up
# 浏览器登录，用和主 Mac 同一个账号
tailscale status  # 确认在线
```

## 2. 拉项目 + 环境

```bash
git clone <repo-url> wechat-decrypt
cd wechat-decrypt
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 3. 编译密钥扫描器

```bash
/usr/bin/cc -O2 -o find_all_keys_macos find_all_keys_macos.c -framework Foundation
```

## 4. 重签名微信 + 提取密钥

```bash
# 解除 Hardened Runtime（微信每次升级后需重做）
sudo codesign --force --deep --sign - /Applications/WeChat.app

# 提取密钥（微信必须在运行）
sudo ./find_all_keys_macos
# 输出 all_keys.json
```

## 5. 配置 config.json

找 wxid：
```bash
ls ~/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/
```

```json
{
    "db_dir": "/Users/<user>/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/<wxid>/db_storage",
    "keys_file": "all_keys.json",
    "decrypted_dir": "decrypted",
    "decoded_image_dir": "decoded_images",
    "wechat_process": "WeChat"
}
```

## 6. 注册 MCP

```bash
claude mcp add wechat -- $(pwd)/venv/bin/python $(pwd)/mcp_server.py
```

重载 Claude Code 会话即可查询微信数据。
