"""Refresh the standalone guest fixture from the committed backend evidence."""
import json
import re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
path=root/"docs/guest-demo.html"
html=path.read_text(encoding="utf-8")
fixture=json.loads((root/"docs/seeded-evidence.json").read_text(encoding="utf-8"))
safe=json.dumps(fixture,separators=(",",":"),ensure_ascii=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
marker=r'(<script type="application/json" id="fixture">).*?(</script>)'
updated,count=re.subn(marker,lambda m:m.group(1)+safe+m.group(2),html,flags=re.S)
if count!=1:
    raise SystemExit("Expected exactly one embedded guest fixture")
path.write_text(updated,encoding="utf-8")
print("Guest fixture refreshed from seeded-evidence.json")
