# 使用指南

## 解密后的数据在哪

解密后的数据库在 `decrypted/` 目录下，按照原始微信目录结构组织：

```
decrypted/
├── message/
│   ├── message_0.db    # 聊天记录（最大，近期消息）
│   ├── message_1.db    # 聊天记录
│   ├── message_2.db    # 聊天记录
│   ├── ...
│   ├── media_0.db      # 媒体文件索引
│   └── biz_message_0.db # 公众号/服务号消息
├── contact/
│   └── contact.db      # 联系人、群聊信息
├── session/
│   └── session.db      # 会话列表（最新消息摘要、未读数）
└── ...
```

## 方式一：Claude Code 查询（推荐）

注册 MCP Server 后，直接在对话中用自然语言查询：

```
# 查看最近会话
> 帮我看看微信最近的会话

# 查看某个群的聊天记录
> 帮我看一下「时间到，撤退！」群最近的消息

# 搜索关键词
> 搜一下谁提到过"claude"

# 按时间范围查询
> 帮我看一下XX群3月1日到3月7日的聊天

# 查看联系人
> 帮我找一下姓张的联系人
```

可用的 MCP 工具：

| 工具 | 用途 |
|---|---|
| `get_recent_sessions` | 最近会话列表（含消息摘要、未读数） |
| `get_chat_history` | 指定聊天的消息记录，支持时间范围和分页 |
| `search_messages` | 搜索消息，支持关键词、聊天对象、时间范围 |
| `get_contacts` | 搜索/列出联系人 |
| `get_new_messages` | 获取新消息 |

## 方式二：直接查 SQLite

解密后的 `.db` 文件就是标准 SQLite 数据库，可直接用工具打开：

```bash
# 命令行
sqlite3 decrypted/session/session.db "SELECT * FROM SessionTable LIMIT 10"

# GUI 工具
# 推荐: DB Browser for SQLite (brew install db-browser-for-sqlite)
```

### 常用 SQL 示例

**查看会话列表：**
```sql
SELECT Username, Nickname, Content, CreateTime
FROM decrypted/session/session.db
ORDER BY CreateTime DESC
LIMIT 20;
```

**查看某个群的消息（以 message_0.db 为例）：**
```sql
SELECT CreateTime, Des, Message, Type, MesSvrID
FROM decrypted/message/message_0.db
WHERE Des LIKE '%群名%'
ORDER BY CreateTime DESC
LIMIT 50;
```

**查看联系人：**
```sql
SELECT userName, displayName, alias, type
FROM decrypted/contact/contact.db
WHERE type = 'chatroom';  -- 只查群聊
```

## 方式三：MCP Server 单独调用

不通过 Claude Code，也可以在脚本中直接调用 MCP Server 的 HTTP API：

```bash
# 启动 MCP Server 的 HTTP 模式
python mcp_server.py --transport http --port 8765
```

然后通过 HTTP 请求查询：
```bash
curl -X POST http://localhost:8765/call-tool \
  -H "Content-Type: application/json" \
  -d '{"name": "get_chat_history", "arguments": {"chat_name": "时间到，撤退！", "limit": 10}}'
```

## 更新密钥

微信密钥在进程生命周期内不变，但重启微信后密钥可能需要重新提取。如果查询时出现解密错误，重新运行：

```bash
sudo ./find_all_keys_macos
python decrypt_db.py
```
