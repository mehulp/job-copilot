"""Expose the copilot's tools to any MCP client."""
from mcp.server.mcpserver import MCPServer
from copilot.tools import REGISTRY, TOOLS

def build_server(registry: dict = REGISTRY, tools: list[dict] = TOOLS) -> MCPServer:
    # TODO 1: create the server.
    #         Hint 1: MCPServer takes a name, a plain string clients will show.
    # TODO 2: loop over tools. For each spec, find its function in registry.
    #         Hint 1: spec["name"] is the key into registry.
    # TODO 3: register that function with the server.
    #         Hint 1: server.add_tool(function, name=..., description=...)
    # TODO 4: return the server.
    server = MCPServer(name="job-copilot", description="A copilot for job applications")
    for spec in tools:
        func = registry[spec["name"]]
        server.add_tool(func, name=spec["name"], description=spec["description"])
    return server

def main() -> None:
    """Run the server."""
    # TODO 5: build the server and run it.
    #         Hint 1: server.run() runs the server forever.
    #         Hint 2: you can pass host="
    server = build_server()
    server.run()

if __name__ == "__main__":
    main()