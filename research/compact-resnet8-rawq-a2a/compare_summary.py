"""Verify published normalized counts against local replay; no raw logs in the cut."""
import json
from pathlib import Path
import sys
published=json.loads((Path(__file__).resolve().parent/"results.json").read_text())
trace=json.loads(Path(sys.argv[1]).read_text())
assert len(Path(sys.argv[2]).read_bytes().splitlines())==published["trace_lines_per_view"]
assert published["transport"]=={k:v for k,v in trace.items() if k!="directed"}
print("A2a fixture counts match published summary")
