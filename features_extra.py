# -*- coding: utf-8 -*-
"""微信 MCP 扩展工具：收藏、朋友圈、账单、公众号消息。

独立模块，挂在 mcp_server.py 上（文件末尾 import 本模块即注册工具），
避免主文件继续膨胀。旧代码不做改动。
"""

import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime

from mcp_server import (
    mcp,
    _cache,
    _parse_int,
    _parse_xml_root,
    _parse_time_range,
    _collapse_text,
    _decompress_content,
    _format_message_text,
    get_contact_names,
)

# ============ 收藏查询 ============

_FAV_TYPE_NAMES = {
    1: '文本/笔记', 2: '图片', 3: '链接', 4: '语音', 5: '文件',
    8: '视频', 14: '位置', 19: '其他',
}


def _parse_favitem_xml(content):
    """解析 <favitem> XML，返回 (desc, fromusr)"""
    root = _parse_xml_root(content)
    if root is None:
        return '', ''
    desc = _collapse_text(root.findtext('desc') or '')
    src = root.find('source')
    fromusr = ''
    if src is not None:
        fromusr = (src.findtext('fromusr') or '').strip()
    return desc, fromusr


@mcp.tool()
def get_favorites(keyword: str = "", fav_type: int = 0, limit: int = 20, offset: int = 0) -> str:
    """查询微信收藏的内容（笔记/链接/图片/文件等），支持关键词和类型过滤。

    Args:
        keyword: 描述关键词，模糊匹配（如"API"、"知识库"）
        fav_type: 收藏类型过滤，0=全部；1=文本/笔记 2=图片 3=链接 5=文件 8=视频
        limit: 返回条数，默认20
        offset: 偏移量，用于分页
    """
    path = _cache.get(os.path.join("favorite", "favorite.db"))
    if not path:
        return "错误: 无法解密 favorite.db"

    with closing(sqlite3.connect(path)) as conn:
        sql = "SELECT local_id, type, update_time, content FROM fav_db_item WHERE 1=1"
        params = []
        if keyword:
            sql += " AND content LIKE ?"
            params.append(f"%{keyword}%")
        if fav_type:
            sql += " AND type = ?"
            params.append(fav_type)
        sql += " ORDER BY update_time DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        rows = conn.execute(sql, params).fetchall()

    if not rows:
        return f"未找到收藏{('（关键词: ' + keyword + '）') if keyword else ''}"

    results = []
    for _local_id, ftype, ut, content in rows:
        desc, fromusr = _parse_favitem_xml(content)
        type_name = _FAV_TYPE_NAMES.get(ftype, f'type={ftype}')
        time_str = datetime.fromtimestamp(ut).strftime('%Y-%m-%d %H:%M') if ut else '?'
        entry = f"[{time_str}] [{type_name}]"
        if fromusr:
            entry += f" 来源: {fromusr}"
        entry += f"\n  {desc[:200] if desc else '(无内容)'}"
        results.append(entry)

    header = f"收藏 {len(results)} 条（offset={offset}, limit={limit}"
    if keyword:
        header += f", 关键词: {keyword}"
    header += "）"
    return header + ":\n\n" + "\n\n".join(results)


# ============ 朋友圈查询 ============


def _parse_sns_timeline(content):
    """解析朋友圈 SnsDataItem XML，返回 (contentDesc, createTime)"""
    root = _parse_xml_root(content)
    if root is None:
        return '', 0
    tl = root.find('.//TimelineObject')
    if tl is None:
        return '', 0
    desc = _collapse_text(tl.findtext('contentDesc') or '')
    create_time = _parse_int(tl.findtext('createTime'), 0)
    return desc, create_time


@mcp.tool()
def get_moments(limit: int = 20, offset: int = 0, username: str = "") -> str:
    """查询朋友圈动态内容。

    Args:
        limit: 返回条数，默认20
        offset: 偏移量，用于分页
        username: 按发布者过滤（wxid 或昵称，模糊匹配），空=全部
    """
    path = _cache.get(os.path.join("sns", "sns.db"))
    if not path:
        return "错误: 无法解密 sns.db"

    with closing(sqlite3.connect(path)) as conn:
        rows = conn.execute("SELECT tid, user_name, content FROM SnsTimeLine").fetchall()

    names = get_contact_names()
    entries = []
    for _tid, uname, content in rows:
        desc, create_time = _parse_sns_timeline(content)
        if not desc and not create_time:
            continue
        if username and username not in uname:
            continue
        entries.append((create_time, uname, desc))

    entries.sort(key=lambda x: x[0], reverse=True)
    paged = entries[offset:offset + limit]

    if not paged:
        return "未找到朋友圈动态"

    results = []
    for create_time, uname, desc in paged:
        display = names.get(uname, uname)
        time_str = datetime.fromtimestamp(create_time).strftime('%Y-%m-%d %H:%M') if create_time else '?'
        results.append(f"[{time_str}] {display}:\n  {desc[:200] if desc else '(无内容)'}")

    return f"朋友圈 {len(paged)} 条（offset={offset}, limit={limit}）:\n\n" + "\n\n".join(results)


# ============ 红包/转账/群收款 ============


def _extract_red_packet_count(native_url):
    """从红包 native_url 提取总个数 total_num"""
    m = re.search(r'[?&]total_num=(\d+)', native_url or '')
    return int(m.group(1)) if m else 0


@mcp.tool()
def get_payments(kind: str = "all", limit: int = 20, offset: int = 0) -> str:
    """查询红包、转账、群收款记录。

    说明：本地数据库不保存红包/转账的金额明文（金额只在客户端显示），
    因此本工具提供会话、收发双方、时间、红包个数等信息。

    Args:
        kind: all=全部；red_packet=红包；transfer=转账；group_pay=群收款
        limit: 返回条数，默认20
        offset: 偏移量，用于分页
    """
    if kind not in ("all", "red_packet", "transfer", "group_pay"):
        return f"错误: 未知类型 {kind}（可选 all/red_packet/transfer/group_pay）"

    path = _cache.get(os.path.join("general", "general.db"))
    if not path:
        return "错误: 无法解密 general.db"

    names = get_contact_names()
    results = []

    with closing(sqlite3.connect(path)) as conn:
        if kind in ("all", "transfer"):
            rows = conn.execute(
                "SELECT session_name, pay_payer, pay_receiver, begin_transfer_time "
                "FROM transferTable ORDER BY begin_transfer_time DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            for session_name, payer, receiver, t in rows:
                time_str = datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M') if t else '?'
                payer_d = names.get(payer, payer)
                receiver_d = names.get(receiver, receiver)
                session = names.get(session_name, session_name)
                results.append(f"[转账] [{time_str}] {session}\n  {payer_d} → {receiver_d}")

        if kind in ("all", "red_packet"):
            rows = conn.execute(
                "SELECT session_name, sender_user_name, native_url, hb_type, receive_status "
                "FROM redEnvelopeTable ORDER BY rowid DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            for session_name, sender, native_url, hb_type, receive_status in rows:
                count = _extract_red_packet_count(native_url)
                sender_d = names.get(sender, sender)
                session = names.get(session_name, session_name)
                count_txt = f"，共{count}个" if count else ""
                results.append(f"[红包] {session}\n  {sender_d}{count_txt}（hb_type={hb_type}, status={receive_status}）")

        if kind in ("all", "group_pay"):
            rows = conn.execute(
                "SELECT session_name, message_create_time FROM groupPayTable "
                "ORDER BY message_create_time DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            for session_name, t in rows:
                time_str = datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M') if t else '?'
                session = names.get(session_name, session_name)
                results.append(f"[群收款] [{time_str}] {session}")

    if not results:
        return "未找到相关记录"

    kind_txt = {'all': '红包/转账/群收款', 'red_packet': '红包',
                'transfer': '转账', 'group_pay': '群收款'}[kind]
    return f"{kind_txt}记录 {len(results)} 条:\n\n" + "\n\n".join(results)


# ============ 公众号消息查询 ============


def _biz_msg_table_names(path):
    with closing(sqlite3.connect(path)) as conn:
        return [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Msg_%'"
        )]


@mcp.tool()
def get_biz_messages(keyword: str = "", limit: int = 20, offset: int = 0) -> str:
    """单独搜索公众号（订阅号/服务号）发的消息。

    与 get_chat_history 的区别：这里只查公众号消息库，找公众号文章更聚焦，
    链接类消息会附带完整 URL。

    Args:
        keyword: 关键词（匹配解压后的消息内容），空=返回最近消息
        limit: 返回条数，默认20
        offset: 偏移量，用于分页
    """
    path = _cache.get(os.path.join("message", "biz_message_0.db"))
    if not path:
        return "错误: 无法解密 biz_message_0.db"

    tables = _biz_msg_table_names(path)
    if not tables:
        return "未找到公众号消息库"

    names = get_contact_names()
    collected = []
    per_table = max(200, limit * 5)

    with closing(sqlite3.connect(path)) as conn:
        for t in tables:
            try:
                rows = conn.execute(
                    f'SELECT local_id, local_type, create_time, real_sender_id, '
                    f'message_content, WCDB_CT_message_content FROM "{t}" '
                    f'ORDER BY create_time DESC LIMIT ?',
                    (per_table,),
                ).fetchall()
            except sqlite3.Error:
                continue
            for lid, ltype, create_time, sender_id, blob, ct in rows:
                content = _decompress_content(blob, ct)
                if content is None:
                    continue
                if keyword and keyword not in content:
                    continue
                _s, text = _format_message_text(
                    lid, ltype, content, False, '', '', names
                )
                if not text:
                    text = '(无法解析内容)'
                collected.append((create_time, sender_id, text))

    collected.sort(key=lambda x: x[0] or 0, reverse=True)
    paged = collected[offset:offset + limit]

    if not paged:
        return f"未找到公众号消息{('（关键词: ' + keyword + '）') if keyword else ''}"

    results = []
    for create_time, sender_id, text in paged:
        time_str = datetime.fromtimestamp(create_time).strftime('%Y-%m-%d %H:%M') if create_time else '?'
        line = f"[{time_str}] {text}"
        results.append(line)

    header = f"公众号消息 {len(paged)} 条（offset={offset}, limit={limit}"
    if keyword:
        header += f", 关键词: {keyword}"
    header += "）"
    return header + ":\n\n" + "\n\n".join(results)


# ============ FTS 全文快速搜索 ============

_FTS_TABLES = [f"message_fts_v4_{i}_content" for i in range(4)]


def _fts_escape_like(keyword):
    """转义 LIKE 模式中的通配符，避免关键词里的 % _ 干扰"""
    return (keyword or '').replace('\\', '\\\\').replace('%', r'\%').replace('_', r'\_')


@mcp.tool()
def search_messages_fast(keyword: str, limit: int = 20, offset: int = 0,
                         start_time: str = "", end_time: str = "") -> str:
    """基于全文索引的快速消息搜索（比 search_messages 快约 100 倍）。

    复用微信内置的 FTS 索引（已解压的格式化文本），覆盖约 85% 的消息。
    若想搜索到全部消息（含未被索引的 15%），请改用 search_messages。

    Args:
        keyword: 搜索关键词
        limit: 返回条数，默认20
        offset: 偏移量，用于分页
        start_time / end_time: 时间范围，格式 YYYY-MM-DD 或 YYYY-MM-DD HH:MM
    """
    keyword = (keyword or '').strip()
    if not keyword:
        return "错误: 请输入搜索关键词"

    path = _cache.get(os.path.join("message", "message_fts.db"))
    if not path:
        return "错误: 无法解密 message_fts.db"

    start_ts, end_ts = _parse_time_range(start_time, end_time)
    pattern = f"%{_fts_escape_like(keyword)}%"

    with closing(sqlite3.connect(path)) as conn:
        cur = conn.cursor()
        # session_id(rowid) -> username
        id2name = {}
        try:
            for rowid, uname in cur.execute("SELECT rowid, username FROM name2id"):
                id2name[rowid] = uname
        except sqlite3.Error:
            pass

        hits = []
        for table in _FTS_TABLES:
            try:
                rows = cur.execute(
                    f"SELECT c0, c3, c4, c6 FROM {table} WHERE c0 LIKE ? ESCAPE '\\'",
                    (pattern,),
                ).fetchall()
            except sqlite3.Error:
                continue
            for acontent, ltype, session_id, create_time in rows:
                if start_ts and (not create_time or create_time < start_ts):
                    continue
                if end_ts and (not create_time or create_time > end_ts):
                    continue
                hits.append((create_time, session_id, acontent))

    hits.sort(key=lambda x: x[0] or 0, reverse=True)
    paged = hits[offset:offset + limit]

    if not paged:
        header = f"快速搜索 \"{keyword}\" 无结果"
        if start_time or end_time:
            header += f"\n时间范围: {start_time or '最早'} ~ {end_time or '最新'}"
        header += "\n提示: 若消息未被 FTS 索引（约15%），请改用 search_messages 全量搜索"
        return header

    names = get_contact_names()
    results = []
    for create_time, session_id, acontent in paged:
        uname = id2name.get(session_id, '')
        display = names.get(uname, uname or f'session#{session_id}')
        time_str = datetime.fromtimestamp(create_time).strftime('%Y-%m-%d %H:%M') if create_time else '?'
        text = _collapse_text(acontent or '')
        if len(text) > 300:
            text = text[:300] + '...'
        results.append(f"[{time_str}] [{display}] {text}")

    header = f"快速搜索 \"{keyword}\" 找到 {len(paged)} 条（FTS索引, offset={offset}, limit={limit}）"
    if start_time or end_time:
        header += f"\n时间范围: {start_time or '最早'} ~ {end_time or '最新'}"
    return header + ":\n\n" + "\n\n".join(results)
