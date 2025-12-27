from pathlib import Path
import json
import hippogriffe

s = hippogriffe.simplify_package(
    "trendify",
    include_source=True,
    include_docstring=False,
    sanitize_data=True,
)
Path(__file__).with_suffix(".json").write_text(json.dumps(s, indent=2))
