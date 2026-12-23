"""List Gemini models your key can call with generateContent.  python3 tools/list_gemini_models.py"""
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from travelgenie import config  # noqa: E402

if not config.GEMINI_API_KEY:
    sys.exit("Set GEMINI_API_KEY in .env first")
req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                             headers={"x-goog-api-key": config.GEMINI_API_KEY})
models = json.loads(urllib.request.urlopen(req, timeout=30).read()).get("models", [])
for m in models:
    if "generateContent" in m.get("supportedGenerationMethods", []):
        print(m["name"].removeprefix("models/"), "-", m.get("displayName", ""))
