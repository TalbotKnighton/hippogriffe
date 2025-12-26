from pathlib import Path
import json
import hippogriffe

s = hippogriffe.simplify_package("numpy")
Path(__file__).with_suffix(".json").write_text(json.dumps(s, indent=2))
