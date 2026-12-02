import base64
import io
import os
import socket
import threading
import webbrowser
from flask import Flask, request, render_template_string, redirect, url_for
import qrcode

app = Flask(__name__)
app.secret_key = "attendance_secret_key"

OUTPUT_FILE = "attendance.txt"
CONFIRMATION_IMAGE_URL = (
    "https://imgs.search.brave.com/zMKAPJTxcGqdV8t_kOaSiucJ0kROJMLY7JJgMrkLwzU/"
    "rs:fit:860:0:0:0/g:ce/aHR0cHM6Ly9pLnBp/bmltZy5jb20vb3Jp/Z2luYWxzLzk0Lzlk/"
    "LzJkLzk0OWQyZGI3/NDQxZjNjZWU2ODdlNzIzOGY4MzRjZmQz/LmpwZw"
)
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
    </style>
</head>
<body>
    <div class="card">
        <h1>Event Check-In</h1>
        <p>Enter your student username to record attendance.</p>
        <form method="POST" action="/submit">
            <input type="text" name="username" placeholder="e.g. jsmith24" required autofocus autocomplete="off">
            <button type="submit">Confirm Attendance</button>
        </form>
    </div>
</body>
</html>
"""

DONE_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Attendance Recorded</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
        body { background: #f0f2f5; display: flex; align-items: center; justify-content: center; min-height: 100vh; padding: 1rem; }
        .card { background: #fff; padding: 2rem; border-radius: 12px; box-shadow: 0 4px 14px rgba(0,0,0,0.08); width: 100%; max-width: 420px; text-align: center; }
        h1 { font-size: 1.4rem; margin-bottom: 0.5rem; color: #1a1a1a; }
        p { font-size: 0.95rem; color: #555; margin-bottom: 1.25rem; }
        img { max-width: 100%; max-height: 300px; border-radius: 8px; object-fit: contain; margin-bottom: 1.25rem; }
        a.back-link { display: inline-block; font-size: 0.9rem; color: #2563eb; text-decoration: none; font-weight: 600; }
        a.back-link:hover { text-decoration: underline; }
    </style>
</head>
<body>
    <div class="card">
        <h1>{{ heading }}</h1>
        <p>{{ message }}</p>
        <img src="{{ image_url }}" alt="Attendance confirmation image"><br>
        <a class="back-link" href="/">Back to check-in</a>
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
        .url-box { font-size: 1.1rem; font-weight: bold; color: #1d4ed8; background: #eff6ff; padding: 0.6rem 1rem; border-radius: 6px; display: inline-block; margin-bottom: 0.75rem; word-break: break-all; }
        .count-text { color: #475569; font-size: 0.95rem; }
    </style>
</head>
<body>
    <div class="container">
        <h2>Scan for Attendance</h2>
        <p style="color: #64748b; margin-top: 0.25rem;">Connect to the local Wi-Fi and scan:</p>
        <img class="qr" src="data:image/png;base64,{{ qr_code }}" alt="QR Code"><br>
        <div class="url-box">{{ student_url }}</div>
        <p class="count-text">{{ count }} recorded in {{ output_file }}</p>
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
            return redirect(url_for("done", status="exists", username=username))

        usernames.append(username)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(",".join(usernames))

    return redirect(url_for("done", status="recorded", username=username))


@app.route("/done")
def done():
    status = request.args.get("status", "recorded")
    username = request.args.get("username", "")

    if status == "exists":
        heading = "Already Recorded"
        message = f"'{username}' is already in {OUTPUT_FILE}."
    else:
        heading = "Attendance Recorded"
        message = f"Recorded '{username}' successfully."

    return render_template_string(
        DONE_PAGE,
        heading=heading,
        message=message,
        image_url=CONFIRMATION_IMAGE_URL,
    )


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
        count=count,
        output_file=OUTPUT_FILE,
    )


if __name__ == "__main__":
    threading.Timer(1.0, lambda: webbrowser.open("http://localhost:5000/admin")).start()
    app.run(host="0.0.0.0", port=5000, debug=False)