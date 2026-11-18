import asyncio
import sys

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters


async def main() -> None:
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "copilot.mcp_server"], env={"PYTHONPATH": "."}
    )
    async with Client(params) as client:
        listing = await client.list_tools()
        print("tools over stdio:", sorted(tool.name for tool in listing.tools))
        result = await client.call_tool("list_cv_bullets", {})
        print("is_error:", result.is_error, "| bullets returned:", len(result.content) > 0)


asyncio.run(main())