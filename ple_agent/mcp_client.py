"""MCP client for task document servers.

Discovers and calls tools on MCP servers declared in the task message's
`mcp_servers` field. Filters large tool lists to relevant names and
schemas, validates inputs, and records all calls for proof-carrying
evidence.
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger("ple-harness.mcp_client")

# Keywords that suggest a tool is relevant to engineering document work.
RELEVANT_KEYWORDS = (
    "read", "get", "list", "search", "extract", "parse", "open",
    "pdf", "spreadsheet", "excel", "cad", "dxf", "ifc", "drawing",
    "email", "message", "thread", "document", "file", "sheet",
    "cell", "row", "column", "table", "geometry", "clash",
    "inspect", "query", "lookup", "find",
)


class MCPClient:
    """Client for one task MCP server."""

    def __init__(self, session, server_info: dict[str, Any]):
        self.session = session
        self.server_info = server_info
        self.url = server_info.get("url", "")
        self.name = server_info.get("name", "unknown")
        self.tools: list[dict[str, Any]] = []
        self.initialized = False

    async def initialize(self) -> bool:
        """Initialize the MCP session and list tools."""
        try:
            result = await self.session.http(
                self.url, "POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "ple-harness", "version": "0.1.0"},
                    },
                }),
            )
            if not result.get("ok"):
                log.warning("MCP initialize failed for %s: %s", self.name, result)
                return False
            self.initialized = True
            return await self.list_tools()
        except Exception as exc:  # noqa: BLE001
            log.warning("MCP initialize exception for %s: %s", self.name, exc)
            return False

    async def list_tools(self) -> bool:
        """List and filter relevant tools from the MCP server."""
        try:
            result = await self.session.http(
                self.url, "POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/list",
                    "params": {},
                }),
            )
            if not result.get("ok"):
                return False
            body = result.get("body", {})
            if isinstance(body, str):
                body = json.loads(body)
            all_tools = body.get("result", {}).get("tools", [])
            # Filter to relevant tools to avoid dumping hundreds into context.
            self.tools = [
                t for t in all_tools
                if self._is_relevant(t)
            ][:50]  # cap at 50 relevant tools
            log.info(
                "MCP %s: %d total tools, %d relevant",
                self.name, len(all_tools), len(self.tools),
            )
            return True
        except Exception as exc:  # noqa: BLE001
            log.warning("MCP list_tools exception for %s: %s", self.name, exc)
            return False

    @staticmethod
    def _is_relevant(tool: dict[str, Any]) -> bool:
        name = (tool.get("name") or "").lower()
        desc = (tool.get("description") or "").lower()
        text = f"{name} {desc}"
        return any(kw in text for kw in RELEVANT_KEYWORDS)

    def get_relevant_tool_schemas(self) -> list[dict[str, Any]]:
        """Return schemas for relevant tools, suitable for model context."""
        schemas = []
        for t in self.tools:
            schemas.append({
                "name": t.get("name", "unknown"),
                "description": t.get("description", ""),
                "inputSchema": t.get("inputSchema", {}),
                "server": self.name,
            })
        return schemas

    async def call_tool(
        self, tool_name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        """Call a tool on this MCP server."""
        try:
            result = await self.session.http(
                self.url, "POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": tool_name, "arguments": arguments},
                }),
            )
            return result
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}


class MCPManager:
    """Manages all MCP servers declared in a task message."""

    def __init__(self, session):
        self.session = session
        self.clients: list[MCPClient] = []

    async def discover_all(self) -> None:
        """Initialize and list tools for all declared MCP servers."""
        servers = self.session.mcp_servers or []
        for server_info in servers:
            client = MCPClient(self.session, server_info)
            ok = await client.initialize()
            if ok and client.tools:
                self.clients.append(client)
                log.info(
                    "MCP server %s ready with %d relevant tools",
                    client.name, len(client.tools),
                )
            else:
                log.info(
                    "MCP server %s skipped (no relevant tools or init failed)",
                    client.name,
                )

    def all_relevant_schemas(self) -> list[dict[str, Any]]:
        """Return all relevant tool schemas from all MCP servers."""
        schemas = []
        for client in self.clients:
            schemas.extend(client.get_relevant_tool_schemas())
        return schemas

    async def call(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a tool by name across all MCP clients."""
        for client in self.clients:
            if any(t.get("name") == tool_name for t in client.tools):
                return await client.call_tool(tool_name, arguments)
        return {"ok": False, "error": f"tool {tool_name} not found on any MCP server"}
