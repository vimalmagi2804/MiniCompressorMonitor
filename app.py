import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, render_template_string, request

app = Flask(__name__)

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "compressor.db"
HIGH_TEMP = 100  # ℃ 이상이면 빨간색


def create_database():
    """schema.sql 을 읽어서 테이블을 만듭니다 (이미 있으면 그대로 둡니다)."""
    conn = sqlite3.connect(DB_PATH)
    conn.executescript((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))
    conn.close()


@app.route("/collect", methods=["POST"])
def collect():
    """Step 1: 데이터를 받아서 DB에 저장합니다."""
    try:
        body = request.get_json()
        values = {item["name"]: item["value"] for item in body["data"]}
        row = (
            body["gateway_id"],
            body["slave_id"],
            values["RUN_STATE"],
            values["AIR_P"],
            values["DISC_T"],
            values["MOTOR_POW"],  # 원본 값(W) 그대로 저장
            datetime.now().isoformat(timespec="seconds"),
        )
    except (KeyError, TypeError):
        return {"result": False}, 400

    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO compressor_readings
        (gateway_id, slave_id, run_state, air_pressure,
         discharge_temp, motor_power_w, received_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, row)
    conn.commit()
    conn.close()
    return {"result": True}


PAGE = """
<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="10">
  <title>미니 컴프레셔 모니터</title>
  <style>
    body { font-family: "Malgun Gothic", sans-serif; margin: 24px; color: #1f2933; }
    .wrap { overflow-x: auto; }
    table { border-collapse: collapse; width: 100%; }
    th, td { border: 1px solid #cbd2d9; padding: 10px 14px; text-align: center; white-space: nowrap; }
    th { background: #f0f4f8; }
    .run  { color: #15803d; font-weight: bold; }
    .stop { color: #6b7280; font-weight: bold; }
    tr.lost td { background: #fde68a; color: #1f2933; }
    tr.hot td { background: #dc2626; color: white; }
  </style>
</head>
<body>
  <h1>미니 컴프레셔 모니터</h1>
  <p>10초마다 자동 새로고침</p>
  <div class="wrap">
  <table>
    <tr><th>게이트웨이</th><th>번호</th><th>상태</th><th>압력</th><th>온도</th><th>전력</th><th>마지막 수신</th></tr>
    {% for r in rows %}
    <tr class="{{ 'lost' if r['lost'] else 'hot' if r['discharge_temp'] >= high_temp else '' }}">
      <td>{{ r['gateway_id'] }}</td>
      <td>{{ r['slave_id'] }}</td>
      {% if r['lost'] %}
      <td>⚠️ 통신 끊김</td>
      {% elif r['run_state'] == 1 %}
      <td class="run">🟢 운전</td>
      {% else %}
      <td class="stop">⚪ 정지</td>
      {% endif %}
      <td>{{ '%.2f' % r['air_pressure'] }} bar</td>
      <td>{{ '%.1f' % r['discharge_temp'] }} ℃</td>
      <td>{{ '%.1f' % (((r['motor_power_w'] / 100 + 0.5) | int) / 10) }} kW</td>
      <td>{{ r['received_at'][11:19] }}</td>
    </tr>
    {% else %}
    <tr><td colspan="7">아직 받은 데이터가 없습니다.</td></tr>
    {% endfor %}
  </table>
  </div>
</body>
</html>
"""


@app.route("/")
def dashboard():
    """Step 2, 3: 컴프레셔마다 가장 최근 값을 보여 줍니다."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT * FROM compressor_readings
        WHERE id IN (
            SELECT MAX(id) FROM compressor_readings
            GROUP BY gateway_id, slave_id
        )
        ORDER BY gateway_id, slave_id
    """).fetchall()
    conn.close()

    rows = [dict(r) for r in rows]
    now = datetime.now()
    for r in rows:
        last = datetime.fromisoformat(r["received_at"])
        r["lost"] = (now - last).total_seconds() >= 30

    return render_template_string(PAGE, rows=rows, high_temp=HIGH_TEMP)


if __name__ == "__main__":
    create_database()
    app.run(debug=True)