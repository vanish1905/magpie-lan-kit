"""Run with a single threaded-pool Gunicorn worker behind TLS."""
import os
import re
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2048
origin = os.environ["JOIN_ORIGIN"].rstrip("/")
gateway = os.environ["JOIN_GATEWAY"].rstrip("/")
password_hash = (Path.home()/".config/magpie-join/password.hash").read_text().strip()
signer = Path.home()/".local/bin/magpie-lan-issue"
attempts = deque()
lock = threading.Lock()
issuing = threading.Lock()


def allowed(ip):
    with lock:
        now = time.monotonic()
        while attempts and attempts[0][0] <= now - 600:
            attempts.popleft()
        if len(attempts) >= 60 or sum(addr == ip for _, addr in attempts) >= 6:
            return False
        attempts.append((now, ip))
        return True


@app.after_request
def headers(response):
    response.headers.update({
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
    })
    return response


@app.get("/")
def index():
    return render_template("join.html", gateway=gateway)


@app.post("/join")
def join():
    def fail(message, status):
        if request.is_json:
            return jsonify(error=message), status
        return render_template("join.html", gateway=gateway, error=message), status

    if request.headers.get("Origin", origin if request.is_json else "") != origin:
        return fail("请从管理员提供的加入地址打开页面。", 403)
    if not allowed(request.remote_addr):
        return fail("请求过多，请在 10 分钟后再试。", 429)
    data = request.get_json() if request.is_json else request.form
    if not isinstance(data, dict):
        return fail("请求格式错误。", 400)
    if request.is_json and data.get("gateway") != gateway:
        return fail("网关地址不匹配。", 409)
    device, password = data.get("device"), data.get("password")
    if not isinstance(device, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", device):
        return fail("设备名请用 1 至 30 个英文字母、数字、下划线或短横线。", 400)
    if not isinstance(password, str) or not password or not check_password_hash(password_hash, password):
        return fail("加入密码错误。", 403)
    if not issuing.acquire(blocking=False):
        return fail("正在为其他设备签发，请稍后重试。", 503)
    try:
        result = subprocess.run([str(signer), device, "--temporary"], capture_output=True,
                                stdin=subprocess.DEVNULL, timeout=90)
        key = result.stdout.strip()
        if result.returncode or not re.fullmatch(rb"sk-magpie-[a-zA-Z0-9_.-]+", key):
            app.logger.error("Device issuance failed for %s, check gateway-key list", device)
            return fail("签发失败，请联系管理员检查设备记录。", 503)
    except (OSError, subprocess.TimeoutExpired):
        return fail("签发服务不可用，请联系管理员。", 503)
    finally:
        issuing.release()
    if request.is_json:
        return jsonify(key=key.decode(), gateway=gateway)
    return render_template("join.html", gateway=gateway, key=key.decode(), device=device)
