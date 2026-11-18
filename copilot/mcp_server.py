"""Expose the copilot's tools to any MCP client."""
from mcp.server.mcpserver import MCPServer
from copilot.tools import REGISTRY, TOOLS

def build_server(registry: dict = REGISTRY, tools: list[dict] = TOOLS) -> MCPServer:
    server = MCPServer(name="job-copilot", description="A copilot for job applications")
    for spec in tools:
        func = registry[spec["name"]]
        server.add_tool(func, name=spec["name"], description=spec["description"])
    return server

def main() -> None:
    """Run the server."""
    server = build_server()
    server.run()

if __name__ == "__main__":
    main()