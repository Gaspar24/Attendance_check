import base64
import io
import os
import socket
import threading
import webbrowser
from flask import Flask, request, render_template_string, redirect, url_for, flash
import qrcode

app = Flask(__name__)
app.secret_key = "attendance_secret_key"

OUTPUT_FILE = "attendance.txt"
file_lock = threading.Lock()

def get_local_ip():
    """Detects the machine's local network IP address."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip

LOCAL_IP = get_local_ip()
STUDENT_URL = f"http://{LOCAL_IP}:5000"

STUDENT_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Event Attendance</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
        body { background: #f0f2f5; display: flex; align-items: center; justify-content: center; min-height: 100vh; padding: 1rem; }
        .card { background: #fff; padding: 2rem; border-radius: 12px; box-shadow: 0 4px 14px rgba(0,0,0,0.08); width: 100%; max-width: 400px; text-align: center; }
        h1 { font-size: 1.5rem; margin-bottom: 0.5rem; color: #1a1a1a; }
        p { font-size: 0.9rem; color: #666; margin-bottom: 1.5rem; }
        input[type="text"] { width: 100%; padding: 0.75rem 1rem; border: 1px solid #ccc; border-radius: 8px; font-size: 1rem; margin-bottom: 1rem; }
        button { width: 100%; padding: 0.75rem; background: #2563eb; color: #fff; border: none; border-radius: 8px; font-size: 1rem; font-weight: 600; cursor: pointer; }
        button:hover { background: #1d4ed8; }
        .alert { padding: 0.75rem; border-radius: 8px; font-size: 0.9rem; margin-bottom: 1rem; }
        .alert-success { background: #dcfce7; color: #166534; }
        .alert-warning { background: #fef3c7; color: #92400e; }
    </style>
</head>
<body>
    <div class="card">
        <h1>Event Check-In</h1>
        <p>Enter your student username to record attendance.</p>
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ category }}">{{ message }}</div>
                {% endfor %}
            {% endif %}
        {% endwith %}
        <form method="POST" action="/submit">
            <input type="text" name="username" placeholder="e.g. jsmith24" required autofocus autocomplete="off">
            <button type="submit">Confirm Attendance</button>
        </form>
    </div>
</body>
</html>
"""

ADMIN_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Organizer Dashboard</title>
    <style>
        * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
        body { background: #f8fafc; padding: 2rem; display: flex; flex-direction: column; align-items: center; }
        .container { max-width: 600px; width: 100%; background: #fff; padding: 2rem; border-radius: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.06); text-align: center; }
        img.qr { width: 260px; height: 260px; margin: 1rem 0; border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px; }
        .url-box { font-size: 1.1rem; font-weight: bold; color: #1d4ed8; background: #eff6ff; padding: 0.6rem 1rem; border-radius: 6px; display: inline-block; margin-bottom: 1.5rem; word-break: break-all; }
        textarea { width: 100%; height: 90px; font-size: 0.9rem; padding: 0.6rem; border-radius: 6px; border: 1px solid #cbd5e1; margin-top: 0.5rem; }
        .btn-copy { background: #16a34a; color: white; border: none; padding: 0.6rem 1.2rem; border-radius: 6px; font-weight: 600; cursor: pointer; margin-top: 0.5rem; }
    </style>
</head>
<body>
    <div class="container">
        <h2>Scan for Attendance</h2>
        <p style="color: #64748b; margin-top: 0.25rem;">Connect to the local Wi-Fi and scan:</p>
        <img class="qr" src="data:image/png;base64,{{ qr_code }}" alt="QR Code"><br>
        <div class="url-box">{{ student_url }}</div>

        <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 1.5rem 0;">

        <h3>LMS String ({{ count }} recorded)</h3>
        <textarea id="output" readonly>{{ raw_string }}</textarea><br>
        <button class="btn-copy" onclick="navigator.clipboard.writeText(document.getElementById('output').value); alert('Copied to clipboard!');">Copy LMS String</button>
    </div>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(STUDENT_PAGE)

@app.route("/submit", methods=["POST"])
def submit():
    username = request.form.get("username", "").strip()
    if not username:
        return redirect(url_for("index"))

    with file_lock:
        content = ""
        if os.path.exists(OUTPUT_FILE):
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()

        usernames = [u.strip() for u in content.split(",") if u.strip()]

        if username in usernames:
            flash(f"'{username}' is already recorded.", "warning")
            return redirect(url_for("index"))

        usernames.append(username)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(",".join(usernames))

    flash(f"Recorded '{username}' successfully!", "success")
    return redirect(url_for("index"))

@app.route("/admin")
def admin():
    img = qrcode.make(STUDENT_URL)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    with file_lock:
        content = ""
        if os.path.exists(OUTPUT_FILE):
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()

    count = len([u for u in content.split(",") if u.strip()])
    return render_template_string(
        ADMIN_PAGE,
        qr_code=qr_b64,
        student_url=STUDENT_URL,
        raw_string=content,
        count=count
    )

if __name__ == "__main__":
    threading.Timer(1.0, lambda: webbrowser.open("http://localhost:5000/admin")).start()
    app.run(host="0.0.0.0", port=5000, debug=False)