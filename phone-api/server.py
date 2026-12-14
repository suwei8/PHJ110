#!/usr/bin/env python3
"""phone-api — 轻量手机控制 API (Termux, u0_a185)

- 仅 stdlib；特权操作走 `su -c`（Magisk 已授权 Termux）
- 鉴权：Authorization: Bearer $API_TOKEN（token 放 ~/.phone-api.env，不进代码）
- 端口 8777，仅监听 127.0.0.1（经 frp phj110-api -> 28777 暴露）

接口:
  GET  /health
  GET  /screen.png            当前屏幕截图（root screencap）
  POST /v1/wechat/send        {"text": "..."} 唤醒→开微信→置顶第一聊天→发消息
"""

import base64
import json
import os
import re
import shlex
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8777
ENV_FILE = os.path.expanduser("~/.phone-api.env")
WECHAT = "com.tencent.mm"
LOCK = threading.Lock()

# ---- 坐标（720x1612, 老项目经验：微信屏蔽 uiautomator，只能固定坐标）----
# 聊天列表第一行中心；输入框中心；发送按钮（键盘弹起后出现在输入条右上）
XY_CHAT1 = (360, 215)
XY_INPUT = (329, 1465)
XY_SEND = (658, 943)


def load_tokens():
    """多 token 支持：env API_TOKEN 或 ~/.phone-api.env 里 API_TOKEN=a,b,c
    （也允许 API_TOKEN_2/API_TOKEN_3 行）；返回集合。"""
    out = set()
    for src in [os.environ.get("API_TOKEN", "")]:
        out.update(t.strip() for t in src.split(",") if t.strip())
    try:
        for line in open(ENV_FILE):
            m = re.match(r"\s*(?:export\s+)?API_TOKEN(?:_\d+)?=(.+)", line)
            if m:
                v = m.group(1).strip().strip('"').strip("'")
                out.update(t.strip() for t in v.split(",") if t.strip())
    except OSError:
        pass
    return out


TOKENS = load_tokens()


def run(cmd, timeout=30):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def su(script, timeout=30):
    """root 执行一段 sh 脚本（base64 传递避免引号地狱）"""
    b64 = base64.b64encode(script.encode()).decode()
    return run(f"su -c 'echo {b64} | base64 -d | sh'", timeout=timeout)


def is_screen_on():
    rc, out = su("dumpsys power | grep -E 'mWakefulness='")
    return "Awake" in out


def unlock():
    su("input keyevent 224; sleep 0.4; input keyevent 82; sleep 0.3")


def screencap_bytes():
    rc, out = run("su -c 'screencap -p' | base64", timeout=15)
    if rc == 0:
        try:
            return base64.b64decode(out)
        except Exception:
            pass
    return None


def set_clipboard(text):
    # 走 termux-api（app uid），root 无法直接调
    rc, out = run("termux-clipboard-set " + shlex.quote(text), timeout=10)
    return rc == 0, out


def wechat_send(text):
    steps = []

    ok, out = set_clipboard(text)
    steps.append({"clipboard": ok, "detail": out.strip()[:200]})

    unlock()
    steps.append({"unlock": True})

    # 强杀重开 → 一定停在聊天列表（老项目核心经验）
    # 冷启动可能 3-4s：轮询焦点而不是固定 sleep
    script = f"""
am force-stop {WECHAT}; sleep 0.5
monkey -p {WECHAT} -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
for i in 1 2 3 4 5 6 7 8 9 10; do
  dumpsys window | grep -q 'mCurrentFocus.*{WECHAT}' && break
  sleep 1
done
sleep 1.5
input tap {XY_CHAT1[0]} {XY_CHAT1[1]}
sleep 1.5
# 输入框可能被「无法连接服务器」横幅挡住：点两下 + 验证键盘弹起，否则重试
input tap {XY_INPUT[0]} {XY_INPUT[1]}
sleep 0.8
input tap {XY_INPUT[0]} {XY_INPUT[1]}
sleep 1
dumpsys input_method | grep -q 'mInputShown=true' || {{ input tap {XY_INPUT[0]} {XY_INPUT[1]}; sleep 1.2; }}
input keyevent 279
sleep 2
screencap -p /data/local/tmp/mid.png
input tap {XY_SEND[0]} {XY_SEND[1]}
sleep 0.5
"""
    rc, out = su(script, timeout=30)
    steps.append({"input_flow_rc": rc, "detail": out.strip()[:300]})

    rc2, out2 = run("su -c 'cat /data/local/tmp/mid.png; rm -f /data/local/tmp/mid.png' | base64", timeout=15)
    try:
        steps.append({"mid_screenshot_b64": base64.b64decode(out2) and base64.b64encode(base64.b64decode(out2)).decode()})
    except Exception:
        pass

    png = screencap_bytes()
    return rc == 0 and ok, steps, png


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _auth(self):
        h = self.headers.get("Authorization", "")
        return h.startswith("Bearer ") and h[7:] in TOKENS

    def _reply(self, code, obj=None, raw=None, ctype="application/json"):
        body = raw if raw is not None else json.dumps(obj or {}).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._auth():
            return self._reply(401, {"error": "unauthorized"})
        if self.path == "/health":
            rc, out = run(f"pgrep -c -f {WECHAT} || true")
            return self._reply(200, {
                "ok": True,
                "screen_on": is_screen_on(),
                "wechat_procs": int(out.strip() or 0),
                "ts": int(time.time()),
            })
        if self.path == "/screen.png":
            png = screencap_bytes()
            if png:
                return self._reply(200, raw=png, ctype="image/png")
            return self._reply(500, {"error": "screencap failed"})
        return self._reply(404, {"error": "not found"})

    def do_POST(self):
        if not self._auth():
            return self._reply(401, {"error": "unauthorized"})
        if self.path != "/v1/wechat/send":
            return self._reply(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._reply(400, {"error": "bad json"})
        text = (body.get("text") or "").strip()
        if not text:
            return self._reply(400, {"error": "text required"})
        if len(text) > 20000:
            return self._reply(400, {"error": "text too long"})

        if not LOCK.acquire(timeout=45):
            return self._reply(409, {"error": "busy"})
        try:
            ok, steps, png = wechat_send(text)
            resp = {"ok": ok, "steps": steps}
            if png:
                resp["screenshot_b64"] = base64.b64encode(png).decode()
            return self._reply(200 if ok else 500, resp)
        except Exception as e:
            import traceback
            return self._reply(500, {"error": str(e), "tb": traceback.format_exc()[-800:]})
        finally:
            LOCK.release()


if __name__ == "__main__":
    if not TOKENS:
        raise SystemExit("API_TOKEN missing (env or ~/.phone-api.env)")
    print(f"phone-api on 127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
