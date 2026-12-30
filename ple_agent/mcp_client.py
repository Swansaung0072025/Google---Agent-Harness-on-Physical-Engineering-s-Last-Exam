"""MCP client for task document servers.

Discovers and calls tools on MCP servers declared in the task message's
`mcp_servers` field. Traffic goes through `session.http`, which only allows
URLs under a declared server. Bodies are bytes and responses may be JSON or
server-sent events.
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
    "inspect", "query", "lookup", "find", "measure", "dimension", "count",
)


def _decode_body(body: Any) -> Any:
    """Decode a JSON or server-sent-events response body."""
    if isinstance(body, (bytes, bytearray)):
        text = bytes(body).decode("utf-8", "replace")
    else:
        text = str(body or "")
    text = text.strip()
    if not text:
        return None
    if text.startswith(("{", "[")):
        try:
            return json.loads(text)
        except ValueError:
            return None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            payload = line[5:].strip()
            try:
                return json.loads(payload)
            except ValueError:
                continue
    return None


class MCPClient:
    """Client for one task MCP server."""

    def __init__(self, session, server_info: dict[str, Any]):
        self.session = session
        self.server_info = server_info
        self.url = str(server_info.get("url") or "")
        self.name = str(server_info.get("name") or "unknown")
        self.tools: list[dict[str, Any]] = []
        self.initialized = False
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        self._next_id = 0

    # ------------------------------------------------------------------ #
    # JSON-RPC plumbing
    # ------------------------------------------------------------------ #
    async def _rpc(self, method: str, params: dict[str, Any] | None = None) -> Any:
        self._next_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id,
            "method": method,
            "params": params or {},
        }
        result = await self.session.http(
            self.url, "POST", dict(self.headers), json.dumps(payload).encode()
        )
        for key, value in (result.get("headers") or {}).items():
            if str(key).lower() == "mcp-session-id":
                self.headers["Mcp-Session-Id"] = value
        status = result.get("status")
        if isinstance(status, int) and status >= 400:
            raise RuntimeError(f"HTTP {status} from {self.name}")
        message = _decode_body(result.get("body"))
        if not isinstance(message, dict):
            raise RuntimeError(f"{self.name} returned a non-JSON-RPC response")
        if message.get("error"):
            raise RuntimeError(f"{self.name}: {message['error']}")
        return message.get("result")

    async def initialize(self) -> bool:
        """Initialize the MCP session and list tools."""
        try:
            await self._rpc("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "ple-harness", "version": "0.1.0"},
            })
            self.initialized = True
            # The spec's initialized notification has no id; servers that
            # require it answer with 202 or ignore an id-bearing variant.
            try:
                await self._rpc("notifications/initialized")
            except Exception:  # noqa: BLE001
                pass
            return await self.list_tools()
        except Exception as exc:  # noqa: BLE001
            log.warning("MCP initialize failed for %s: %s", self.name, type(exc).__name__)
            return False

    async def list_tools(self) -> bool:
        """List and filter relevant tools from the MCP server."""
        try:
            result = await self._rpc("tools/list")
            all_tools = []
            if isinstance(result, dict):
                all_tools = result.get("tools") or []
            relevant = [t for t in all_tools if isinstance(t, dict) and self._is_relevant(t)]
            # Never expose zero tools: fall back to the first few when the
            # keyword filter misses (unknown server vocabulary).
            self.tools = (relevant or [t for t in all_tools if isinstance(t, dict)])[:50]
            log.info(
                "MCP %s: %d total tools, %d exposed",
                self.name, len(all_tools), len(self.tools),
            )
            return True
        except Exception as exc:  # noqa: BLE001
            log.warning("MCP list_tools failed for %s: %s", self.name, type(exc).__name__)
            return False

    @staticmethod
    def _is_relevant(tool: dict[str, Any]) -> bool:
        text = f"{tool.get('name') or ''} {tool.get('description') or ''}".lower()
        return any(kw in text for kw in RELEVANT_KEYWORDS)

    def get_relevant_tool_schemas(self) -> list[dict[str, Any]]:
        """Return schemas for relevant tools, suitable for model context."""
        schemas = []
        for t in self.tools:
            schema = t.get("inputSchema") or t.get("input_schema") or {}
            schemas.append({
                "name": str(t.get("name") or "unknown"),
                "description": str(t.get("description") or "")[:700],
                "inputSchema": schema if isinstance(schema, dict) else {},
                "server": self.name,
            })
        return schemas

    def has_tool(self, name: str) -> bool:
        return any(str(t.get("name")) == name for t in self.tools)

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a tool on this MCP server."""
        try:
            result = await self._rpc("tools/call", {"name": tool_name, "arguments": arguments})
            content = result.get("content") if isinstance(result, dict) else result
            is_error = bool(result.get("isError")) if isinstance(result, dict) else False
            return {"ok": not is_error, "body": content, "error": None if not is_error else "tool reported isError"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "body": None, "error": str(exc)}


class MCPManager:
    """Manages all MCP servers declared in a task message."""

    def __init__(self, session):
        self.session = session
        self.clients: list[MCPClient] = []

    async def discover_all(self) -> None:
        """Initialize and list tools for all declared MCP servers."""
        servers = getattr(self.session, "mcp_servers", None) or []
        for server_info in servers:
            if not isinstance(server_info, dict) or not server_info.get("url"):
                continue
            client = MCPClient(self.session, server_info)
            if await client.initialize() and client.tools:
                self.clients.append(client)
                log.info("MCP server %s ready with %d tool(s)", client.name, len(client.tools))
            else:
                log.info("MCP server %s skipped (no tools or init failed)", client.name)

    def all_relevant_schemas(self) -> list[dict[str, Any]]:
        """Return all relevant tool schemas from all MCP servers."""
        schemas: list[dict[str, Any]] = []
        for client in self.clients:
            schemas.extend(client.get_relevant_tool_schemas())
        return schemas

    def has_tool(self, name: str) -> bool:
        return any(client.has_tool(name) for client in self.clients)

    async def call(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a tool by name across all MCP clients."""
        for client in self.clients:
            if client.has_tool(tool_name):
                return await client.call_tool(tool_name, arguments)
        return {"ok": False, "body": None, "error": f"tool {tool_name} not found on any MCP server"}
