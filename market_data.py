from __future__ import annotations

import contextlib
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client


@dataclass(slots=True)
class PortfolioSnapshot:
    holdings: Any
    positions: Any
    margins: Any
    fetched_at: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "holdings": self.holdings,
            "positions": self.positions,
            "margins": self.margins,
            "fetched_at": self.fetched_at,
            "source": self.source,
        }


class KitePortfolioClient:
    TOOL_CANDIDATES = {
        "holdings": ("get_holdings", "holdings", "fetch_holdings"),
        "positions": ("get_positions", "positions", "fetch_positions"),
        "margins": ("get_margins", "margins", "fetch_margins"),
    }

    def __init__(
        self,
        endpoint: str,
        transport: str = "streamable_http",
        auth_token: str | None = None,
        timeout_seconds: int = 45,
    ) -> None:
        self.endpoint = endpoint
        self.transport = transport
        self.auth_token = auth_token
        self.timeout_seconds = timeout_seconds

    async def fetch_portfolio_snapshot(self) -> PortfolioSnapshot:
        async with self._session() as session:
            available_tools = await self._list_tool_names(session)
            holdings = await self._call_tool(session, self._resolve_tool_name("holdings", available_tools))
            positions = await self._call_tool(session, self._resolve_tool_name("positions", available_tools))
            margins = await self._call_tool(session, self._resolve_tool_name("margins", available_tools))

        from utils import utc_now

        return PortfolioSnapshot(
            holdings=holdings,
            positions=positions,
            margins=margins,
            fetched_at=utc_now().isoformat(),
            source=self.endpoint,
        )

    @contextlib.asynccontextmanager
    async def _session(self):
        headers = {"Accept": "application/json, text/event-stream"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        if self.transport == "sse":
            async with sse_client(
                url=self.endpoint,
                headers=headers,
                timeout=timedelta(seconds=self.timeout_seconds),
                sse_read_timeout=timedelta(seconds=self.timeout_seconds),
            ) as streams:
                read_stream, write_stream = streams
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    yield session
            return

        async with streamable_http_client(
            url=self.endpoint,
            headers=headers,
            timeout=timedelta(seconds=self.timeout_seconds),
            sse_read_timeout=timedelta(seconds=self.timeout_seconds),
        ) as streams:
            read_stream, write_stream, _ = streams
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session

    async def _call_tool(self, session: ClientSession, tool_name: str, arguments: dict[str, Any] | None = None) -> Any:
        result = await session.call_tool(tool_name, arguments or {})
        return self._normalize_tool_result(result)

    async def _list_tool_names(self, session: ClientSession) -> set[str]:
        result = await session.list_tools()
        payload = result.model_dump(mode="json") if hasattr(result, "model_dump") else result
        tools = payload.get("tools", []) if isinstance(payload, dict) else []
        return {tool.get("name") for tool in tools if isinstance(tool, dict) and tool.get("name")}

    def _resolve_tool_name(self, resource_name: str, available_tools: set[str]) -> str:
        for candidate in self.TOOL_CANDIDATES[resource_name]:
            if candidate in available_tools:
                return candidate
        raise RuntimeError(
            f"Could not find a Kite MCP tool for {resource_name}. Available tools: {sorted(available_tools)}"
        )

    def _normalize_tool_result(self, result: Any) -> Any:
        if hasattr(result, "model_dump"):
            payload = result.model_dump(mode="json")
        else:
            payload = result

        if isinstance(payload, dict):
            structured = payload.get("structuredContent")
            if structured is not None:
                return structured

            content = payload.get("content")
            if isinstance(content, list) and len(content) == 1:
                item = content[0]
                if isinstance(item, dict) and item.get("type") == "text":
                    return item.get("text")

        return payload
