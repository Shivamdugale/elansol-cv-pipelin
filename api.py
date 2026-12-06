from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import psycopg2
from psycopg2.extras import RealDictCursor

app = FastAPI(title="Elansol Vehicle Analytics API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_URL = "postgresql://neondb_owner:npg_Nzi0R5tAXTOK@ep-quiet-lab-bd2yzr0t-pooler.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require"

def get_conn():
    return psycopg2.connect(DB_URL, cursor_factory=RealDictCursor)

@app.get("/api/stats")
def get_stats():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS total FROM vehicle_events;")
    total = cur.fetchone()["total"]

    cur.execute("SELECT color, COUNT(*) AS count FROM vehicle_events GROUP BY color ORDER BY count DESC;")
    by_color = cur.fetchall()

    cur.execute("SELECT direction, COUNT(*) AS count FROM vehicle_events GROUP BY direction;")
    by_direction = cur.fetchall()

    cur.close()
    conn.close()
    return {"total": total, "by_color": by_color, "by_direction": by_direction}

@app.get("/api/recent")
def get_recent():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, vehicle_id, color, direction,
               TO_CHAR(detected_at, 'YYYY-MM-DD HH24:MI:SS') AS detected_at
        FROM vehicle_events
        ORDER BY id DESC LIMIT 15;
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8" />
      <title>Elansol Vision Analytics Dashboard</title>
      <style>
        body { font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 24px; }
        header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #334155; padding-bottom: 16px; margin-bottom: 24px; }
        h1 { margin: 0; font-size: 24px; color: #38bdf8; }
        .sub { margin: 4px 0 0; color: #94a3b8; font-size: 14px; }
        .badge { background: #065f46; color: #6ee7b7; padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: bold; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 20px; margin-bottom: 28px; }
        .card { background: #1e293b; padding: 20px; border-radius: 12px; border: 1px solid #334155; }
        .kpi { font-size: 42px; font-weight: bold; color: #38bdf8; margin-top: 8px; }
        .row { display: flex; justify-content: space-between; margin-bottom: 8px; }
        table { width: 100%; border-collapse: collapse; text-align: left; }
        th { border-bottom: 1px solid #334155; color: #94a3b8; font-size: 13px; padding: 10px; }
        td { border-bottom: 1px solid #0f172a; padding: 10px; }
      </style>
    </head>
    <body>
      <header>
        <div>
          <h1>Elansol Vision Analytics Dashboard</h1>
          <p class="sub">Real-Time Vehicle Detection, Color Classification & Line-Crossing Telemetry</p>
        </div>
        <span class="badge">● LIVE STREAMING</span>
      </header>
      <div class="grid">
        <div class="card">
          <div style="color:#94a3b8;font-size:14px;">Total Unique Vehicles</div>
          <div class="kpi" id="total">0</div>
        </div>
        <div class="card">
          <div style="color:#94a3b8;font-size:14px;margin-bottom:10px;">Breakdown by Color</div>
          <div id="by-color">Loading...</div>
        </div>
        <div class="card">
          <div style="color:#94a3b8;font-size:14px;margin-bottom:10px;">Traffic Direction</div>
          <div id="by-dir">Loading...</div>
        </div>
      </div>
      <div class="card">
        <h2 style="margin:0 0 16px;font-size:18px;">Live Vehicle Crossing Logs (Neon PostgreSQL)</h2>
        <table>
          <thead>
            <tr>
              <th>Event ID</th>
              <th>Vehicle ID</th>
              <th>Color</th>
              <th>Direction</th>
              <th>Timestamp</th>
            </tr>
          </thead>
          <tbody id="logs"></tbody>
        </table>
      </div>
      <script>
        async function refresh() {
          try {
            const [sRes, rRes] = await Promise.all([fetch('/api/stats'), fetch('/api/recent')]);
            const stats = await sRes.json();
            const recent = await rRes.json();

            document.getElementById('total').textContent = stats.total;
            document.getElementById('by-color').innerHTML = stats.by_color.length
              ? stats.by_color.map(i => `<div class="row"><span>${i.color}</span><strong style="color:#facc15">${i.count}</strong></div>`).join('')
              : '<span style="color:#64748b">No data yet</span>';

            document.getElementById('by-dir').innerHTML = stats.by_direction.length
              ? stats.by_direction.map(i => `<div class="row"><span>${i.direction}</span><strong style="color:#4ade80">${i.count}</strong></div>`).join('')
              : '<span style="color:#64748b">No data yet</span>';

            document.getElementById('logs').innerHTML = recent.map(r => `
              <tr>
                <td>#${r.id}</td>
                <td style="font-weight:bold;color:#38bdf8">VEH-${r.vehicle_id}</td>
                <td>${r.color}</td>
                <td style="color:#4ade80">${r.direction}</td>
                <td style="color:#94a3b8">${r.detected_at}</td>
              </tr>
            `).join('');
          } catch (e) { console.error(e); }
        }
        refresh();
        setInterval(refresh, 2000);
      </script>
    </body>
    </html>
    """