# -*- coding: utf-8 -*-
"""MCP 启动入口。

以「模块」方式加载 mcp_server（避免 __main__/mcp_server 双实例），
import features_extra 注册扩展工具（收藏/朋友圈/账单/公众号消息）。
"""

import argparse

import mcp_server
import features_extra  # noqa: F401  注册扩展工具到 mcp_server.mcp


def main():
    parser = argparse.ArgumentParser(description="WeChat MCP Server")
    parser.add_argument("--http", action="store_true", help="使用 HTTP 传输模式（默认 stdio）")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP 模式监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=8000, help="HTTP 模式监听端口（默认 8000）")
    args = parser.parse_args()

    mcp = mcp_server.mcp
    if args.http:
        mcp.settings.host = args.host
        mcp.settings.port = args.port
        print(f"[MCP] HTTP mode listening on {args.host}:{args.port}", flush=True)
        mcp.run(transport="streamable-http")
    else:
        mcp.run()


if __name__ == "__main__":
    main()
