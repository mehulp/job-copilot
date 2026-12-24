"""A tiny MCP client: start the sample server, list its tools and call them.

Run from the project folder:  python3 demo/mcp_client_demo.py
Offline and free: no model is called. (best_stories needs a local story index, so it is only listed.)
"""
import asyncio
import json
import sys
from pathlib import Path

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent


def show(label: str, result) -> None:
    text = " ".join(block.text for block in result.content if hasattr(block, "text"))
    print(f"{label}: is_error={result.is_error}")
    print("  " + " ".join(text.split())[:150])


async def main() -> None:
    params = StdioServerParameters(
        command=sys.executable, args=[str(ROOT / "demo" / "mcp_sample_server.py")], cwd=str(ROOT)
    )
    async with Client(params) as client:
        listing = await client.list_tools()
        print("tools:", ", ".join(sorted(tool.name for tool in listing.tools)))

        show("list_cv_bullets", await client.call_tool("list_cv_bullets", {}))
        result = await client.call_tool("score_fit", {"jd_path": "data/sample/jd.txt"})
        show("score_fit(data/sample/jd.txt)", result)
        print("  fit_percent =", json.loads(result.content[0].text)["fit_percent"])
        print("A path outside data/ is refused. The server prints a traceback on stderr when it does: expected.")
        show("score_fit(../.env)", await client.call_tool("score_fit", {"jd_path": "../.env"}))


if __name__ == "__main__":
    asyncio.run(main())
