"""Run the copilot's MCP server on the sample data, so it is safe to show and share.

The real server (python3 -m copilot.mcp_server) reads data/cv.json, which is your private CV. This
wrapper points the same tools at the invented sample CV, and changes nothing else.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)  # the tools resolve data/ relative to the project folder

from copilot import tools  # noqa: E402
from copilot.mcp_server import main  # noqa: E402

tools.CV_PATH = "data/sample/cv.json"
# best_stories needs this index. Build it once with:
#   python3 -m copilot index --stories data/sample/demo_stories.json --out data/sample/story_index.json
tools.INDEX_PATH = "data/sample/story_index.json"

if __name__ == "__main__":
    main()
