import sqlite3
from pathlib import Path

conn = sqlite3.connect(Path(__file__).with_name("compressor.db"))

total = conn.execute("SELECT COUNT(*) FROM compressor_readings").fetchone()[0]
print("Total saved readings:", total)

# 최근 6건만 보기
for row in conn.execute("SELECT * FROM compressor_readings ORDER BY id DESC LIMIT 6"):
    print(row)

conn.close()