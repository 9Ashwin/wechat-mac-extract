#!/bin/bash
set -e

echo "=== WeChat MCP 一键安装 ==="
echo ""

# 1. 检查基础环境
echo "[1/6] 检查环境..."
if ! xcode-select -p &>/dev/null; then
    echo "需要 Xcode CLI，安装中..."
    xcode-select --install
    echo "安装完成后重新运行本脚本"
    exit 0
fi

if ! python3 -c "import sys; assert sys.version_info >= (3,10)" 2>/dev/null; then
    echo "需要 Python 3.10+"
    exit 1
fi

# 2. 虚拟环境
echo "[2/6] 创建虚拟环境..."
cd "$(dirname "$0")"
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -q

# 3. 编译密钥扫描器
echo "[3/6] 编译密钥扫描器..."
/usr/bin/cc -O2 -o find_all_keys_macos find_all_keys_macos.c -framework Foundation

# 4. 重签名微信
echo "[4/6] 重签名微信（输入密码）..."
echo "  解除 Hardened Runtime 限制..."
sudo codesign --force --deep --sign - /Applications/WeChat.app
echo "  ✓ 完成（微信升级后需重新执行这一步）"

# 5. 提取密钥
echo "[5/6] 提取加密密钥..."
if ! pgrep -q WeChat; then
    echo "  ⚠ 微信未运行，请先打开微信"
    exit 1
fi
sudo ./find_all_keys_macos
echo "  ✓ all_keys.json 已生成"

# 6. 自动配置 config.json
echo "[6/6] 生成配置..."
WXID=$(ls ~/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/ | grep -E '^wxid_' | head -1)
if [ -z "$WXID" ]; then
    echo "  ⚠ 未找到 wxid，请手动配置 config.json"
    exit 1
fi

cat > config.json << CFGEOF
{
    "db_dir": "$HOME/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/$WXID/db_storage",
    "keys_file": "all_keys.json",
    "decrypted_dir": "decrypted",
    "decoded_image_dir": "decoded_images",
    "wechat_process": "WeChat"
}
CFGEOF
echo "  ✓ config.json 已生成（wxid: $WXID）"

# 注册 MCP
echo ""
echo "=== 注册 MCP Server ==="
claude mcp add wechat -- "$(pwd)/venv/bin/python" "$(pwd)/mcp_server.py"
echo "✓ 注册完成"

echo ""
echo "=== 安装完成 ==="
echo "重新加载 Claude Code 会话，然后试试："
echo "  wechat 最近会话"
echo ""
echo "微信每次升级后只需重跑："
echo "  sudo codesign --force --deep --sign - /Applications/WeChat.app"
echo "  sudo ./find_all_keys_macos"
