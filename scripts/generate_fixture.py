from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sentinel.domain import make_demo, csv_bytes, summary
out=Path(__file__).resolve().parents[1]/'sample-data';out.mkdir(exist_ok=True)
data=make_demo()
for k,v in data.items(): (out/(k+'.csv')).write_bytes(csv_bytes(k,v))
print(summary(data,'2026-12'))
