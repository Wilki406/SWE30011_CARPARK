
import serial
import sqlite3
import time
import re
import threading

from datetime import datetime

from flask import Flask, jsonify, request, render_template

#  CONFIG


SERIAL_PORT = "/dev/cu.usbserial-3120"
BAUD_RATE   = 9600
DB_FILE     = "parking.db"
FLASK_PORT  = 5000

## i was going to add changable thresholds but couldnt get it to work
OPEN_DISTANCE  = 15    # cm
CLOSE_DISTANCE = 10    # cm
LIGHT_LEVEL    = 100   # LDR value

ALERT_COOLDOWN_SECS = 10

#  SERIAL

serial_conn = None
serial_lock = threading.Lock()


def open_serial():
    global serial_conn
    try:
        serial_conn = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=2)
        time.sleep(2)
        print(f"[Serial] Connected  →  {SERIAL_PORT}")
        return True
    except serial.SerialException as e:
        print(f"[Serial ERROR] {e}")
        print("  Update SERIAL_PORT at the top of main.py")
        return False


def send_serial_command(cmd: str):
    with serial_lock:
        if serial_conn and serial_conn.is_open:
            try:
                serial_conn.write((cmd + "\n").encode("utf-8"))
                print(f"[Serial] Sent command: {cmd}")
                return True
            except serial.SerialException as e:
                print(f"[Serial] Write error: {e}")
                return False
    print("[Serial] Cannot send — port not open")
    return False



#  DATABASE

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur  = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS sensor_readings (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp     TEXT    NOT NULL,
            distance_cm   INTEGER NOT NULL,
            ldr_value     INTEGER NOT NULL,
            in_open_zone  INTEGER NOT NULL,
            in_close_zone INTEGER NOT NULL,
            low_light     INTEGER NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS gate_events (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp  TEXT NOT NULL,
            event      TEXT NOT NULL,
            trigger    TEXT NOT NULL,
            distance   INTEGER,
            ldr_value  INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS analytics_alerts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp  TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            detail     TEXT
        )
    """)

    conn.commit()
    conn.close()
    print(f"[DB] SQLite ready  →  {DB_FILE}")


def insert_reading(distance, ldr, in_open_zone, in_close_zone, low_light):
    conn = get_db()
    conn.execute("""
        INSERT INTO sensor_readings
            (timestamp, distance_cm, ldr_value, in_open_zone, in_close_zone, low_light)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (datetime.now().isoformat(), distance, ldr,
          int(in_open_zone), int(in_close_zone), int(low_light)))
    conn.commit()
    conn.close()


def insert_gate_event(event, trigger, distance, ldr):
    conn = get_db()
    conn.execute("""
        INSERT INTO gate_events (timestamp, event, trigger, distance, ldr_value)
        VALUES (?, ?, ?, ?, ?)
    """, (datetime.now().isoformat(), event, trigger, distance, ldr))
    conn.commit()
    conn.close()


def insert_alert(alert_type, detail=""):
    conn = get_db()
    conn.execute("""
        INSERT INTO analytics_alerts (timestamp, alert_type, detail)
        VALUES (?, ?, ?)
    """, (datetime.now().isoformat(), alert_type, detail))
    conn.commit()
    conn.close()


















#  SERIAL PARSING

def parse_line(line: str):
    match = re.search(r"Distance:\s*(-?\d+).*?Light:\s*(\d+)", line)
    if match:
        return int(match.group(1)), int(match.group(2))
    return None

#  EDGE ANALYTICS

_alert_times = {}

_edge_state = {
    "gate_open":     False,
    "in_open_zone":  False,
    "in_close_zone": False,
    "last_distance": 0,
    "last_ldr":      0,
    "low_light":     False,
}


def maybe_alert(alert_type, detail):
    now = time.time()
    if now - _alert_times.get(alert_type, 0) >= ALERT_COOLDOWN_SECS:
        _alert_times[alert_type] = now
        print(f"  ⚡  ALERT  [{alert_type}]  {detail}")
        insert_alert(alert_type, detail)


def run_analytics(distance, ldr, in_open_zone, in_close_zone, low_light):
    prev_open  = _edge_state["in_open_zone"]
    prev_close = _edge_state["in_close_zone"]

    if distance == -1:
        maybe_alert("SENSOR_ERROR", "Ultrasonic timeout")
        return

    if in_open_zone and not prev_open:
        maybe_alert("CAR_APPROACHING", f"Entered open zone at {distance} cm")

    if in_close_zone and not prev_close:
        maybe_alert("CAR_PASSED", f"Entered close zone at {distance} cm")

    if in_open_zone and low_light:
        maybe_alert("LOW_LIGHT_CAR", f"Car at {distance} cm, LDR={ldr}")

    if 0 < distance < 5:
        maybe_alert("OBSTRUCTION_WARNING", f"Object {distance} cm away")

    _edge_state.update({
        "in_open_zone":  in_open_zone,
        "in_close_zone": in_close_zone,
        "last_distance": distance,
        "last_ldr":      ldr,
        "low_light":     low_light,
    })



#  SERIAL READER THREAD


def serial_reader_thread():
    print("[Thread] Serial reader started.")
    while True:
        try:
            if serial_conn is None or not serial_conn.is_open:
                time.sleep(1)
                continue

            raw = serial_conn.readline().decode("utf-8", errors="ignore").strip()

            if not raw:
                continue

            # handle status messages from arduino
            if raw == "STATUS:OPEN":
                _edge_state["gate_open"] = True
                insert_gate_event("GATE_OPENED", "ARDUINO_BUTTON",
                                  _edge_state["last_distance"], _edge_state["last_ldr"])
                print("[Status] Gate OPENED (Arduino button)")
                continue

            elif raw == "STATUS:CLOSED":
                _edge_state["gate_open"] = False
                insert_gate_event("GATE_CLOSED", "ARDUINO_BUTTON",
                                  _edge_state["last_distance"], _edge_state["last_ldr"])
                print("[Status] Gate CLOSED (Arduino button)")
                continue

            parsed = parse_line(raw)
            if parsed is None:
                continue

            distance, ldr = parsed

            in_open_zone  = 0 < distance < OPEN_DISTANCE
            in_close_zone = 0 < distance < CLOSE_DISTANCE
            low_light     = ldr < LIGHT_LEVEL

            print(f"SERIAL IN  dist={distance:>4} cm  |  LDR={ldr:>4}  |  open_zone={int(in_open_zone)}  close_zone={int(in_close_zone)}  low_light={int(low_light)}")

            run_analytics(distance, ldr, in_open_zone, in_close_zone, low_light)
            insert_reading(distance, ldr, in_open_zone, in_close_zone, low_light)

        except Exception as e:
            print(f"[Thread ERROR] {e}")
            time.sleep(1)


















#  FLASK WEB SERVER


app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    conn = get_db()
    row  = conn.execute(
        "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return jsonify({
        "gate_open": _edge_state["gate_open"],
        "latest":    dict(row) if row else {},
    })


@app.route("/api/readings")
def api_readings():
    limit = request.args.get("limit", 60, type=int)
    conn  = get_db()
    rows  = conn.execute("""
        SELECT timestamp, distance_cm, ldr_value, in_open_zone, low_light
        FROM sensor_readings ORDER BY id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in reversed(rows)])


@app.route("/api/alerts")
def api_alerts():
    limit = request.args.get("limit", 20, type=int)
    conn  = get_db()
    rows  = conn.execute("""
        SELECT timestamp, alert_type, detail
        FROM analytics_alerts ORDER BY id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/gate-events")
def api_gate_events():
    limit = request.args.get("limit", 20, type=int)
    conn  = get_db()
    rows  = conn.execute("""
        SELECT timestamp, event, trigger, distance, ldr_value
        FROM gate_events ORDER BY id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/gate", methods=["POST"])
def api_gate():
    data   = request.get_json(force=True)
    action = data.get("action")

    if action not in ("open", "close"):
        return jsonify({"error": "action must be 'open' or 'close'"}), 400

    dist = _edge_state["last_distance"]
    ldr  = _edge_state["last_ldr"]

    if action == "open" and not _edge_state["gate_open"]:
        send_serial_command("OPEN")
        insert_gate_event("GATE_OPENED", "DASHBOARD", dist, ldr)
        _edge_state["gate_open"] = True
        print("[API] Gate OPENED via dashboard")

    elif action == "close" and _edge_state["gate_open"]:
        send_serial_command("CLOSE")
        insert_gate_event("GATE_CLOSED", "DASHBOARD", dist, ldr)
        _edge_state["gate_open"] = False
        print("[API] Gate CLOSED via dashboard")

    return jsonify({"gate_open": _edge_state["gate_open"]})


if __name__ == "__main__":
    print("Success")

    init_db()

    if open_serial():
        t = threading.Thread(target=serial_reader_thread, daemon=True)
        t.start()
    else:
        print("Running without serial... nerd")

    print(f"\n http://localhost:{FLASK_PORT} \n")
    app.run(host="0.0.0.0", port=FLASK_PORT, debug=False)