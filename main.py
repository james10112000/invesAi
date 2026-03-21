from __future__ import annotations

import argparse
import asyncio

from dotenv import load_dotenv

from portfolio_monitor.config import AppConfig
from portfolio_monitor.service import run_once


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Portfolio risk monitor using Kite MCP, Yahoo Finance, and Groq.")
    parser.add_argument("--rules-path", help="Optional rule file override.")
    parser.add_argument("--notifier", help="Override notifier: console, telegram, or email.")
    parser.add_argument("--transport", help="Override MCP transport: streamable_http or sse.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    load_dotenv()
    config = AppConfig.from_env()

    if args.rules_path:
        config.rules_path = args.rules_path
    if args.notifier:
        config.notifier = args.notifier
    if args.transport:
        config.kite_mcp_transport = args.transport

    asyncio.run(run_once(config))


if __name__ == "__main__":
    main()
