import asyncio

from copilot.mcp_server import build_server

FAKE_TOOLS = [{"name": "score_fit", "description": "Score a job description"}]


def fake_score_fit(jd_path: str) -> dict:
    return {"fit_percent": 41, "jd_path": jd_path}


async def main() -> None:
    real = await build_server().list_tools()
    print("real tools:", sorted(tool.name for tool in real))

    server = build_server({"score_fit": fake_score_fit}, FAKE_TOOLS)
    tools = await server.list_tools()
    print("required:", tools[0].input_schema["required"])

    result = await server.call_tool("score_fit", {"jd_path": "jd.txt"})
    print("is_error:", result.is_error)
    print("text:", " ".join(result.content[0].text.split()))

    for label, args in [("missing argument", {}), ("unknown tool", None)]:
        try:
            if args is None:
                await server.call_tool("nope", {})
            else:
                await server.call_tool("score_fit", args)
        except Exception as err:
            print(label, "->", type(err).__name__)


asyncio.run(main())