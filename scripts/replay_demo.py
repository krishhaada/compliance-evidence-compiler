"""Verify and display the recorded offline result without changing local assessment state."""
import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.store import digest
root=Path(__file__).resolve().parents[1]
data=json.loads((root/"eval/recorded-demo.json").read_text());r=data["record"]
assert data["sha256"]==digest(r),"Recording checksum mismatch"
for src in r["source_manifest"]:
    assert hashlib.sha256((root/"data/evidence"/src["filename"]).read_bytes()).hexdigest()==src["sha256"],"Source file changed"
print("REPLAY — recorded offline synthetic run (no AI calls)")
print(json.dumps(r["actual"],indent=2));print(f"Golden agreement: {r['matches']}/{r['total']}")
