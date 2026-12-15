#!/usr/bin/env python3
# sms2mail.py — PHJ110 收件箱 → 邮件转发（手机原生版，跑在 Termux u0_a185）
# 移植自 wky-phone-assistant/onecloud/sms2mail.py：去掉 adb 常驻会话，
# 直接 su -c "content query" 轮询；状态存 $HOME/.sms2mail-last-id；
# SMTP 失败不推进游标，下轮重试不丢信。
import os, re, ssl, smtplib, subprocess, time
from datetime import datetime
from email.message import EmailMessage

ENV_PATH = os.environ.get("SMS2MAIL_ENV", os.path.expanduser("~/.sms2mail.env"))
STATE = os.path.expanduser("~/.sms2mail-last-id")
ROW_RE = re.compile(r"^Row:\s*\d+\s+_id=(\d+),\s*address=(.*?),\s*date=(\d+),\s*body=(.*)$")


def load_env(path):
    env = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip("'\"")
    return env


CFG = load_env(ENV_PATH)
POLL = int(CFG.get("SMS_POLL_SECONDS", "20"))


def log(*a):
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def query_sms(since=None):
    # mms-sms/conversations 而不是 content://sms —— 后者走 sms_restricted 视图，
    # 部分系统把验证码/通知类短信标记后 shell 查不到
    cmd = ["su", "-c",
           'content query --uri content://mms-sms/conversations --projection _id,address,date,body --sort "_id DESC"']
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise RuntimeError(f"query rc={out.returncode} {out.stderr.strip()[:200]}")
    rows, cur = [], None
    for line in out.stdout.splitlines():
        m = ROW_RE.match(line)
        if m:
            cur = {"id": int(m.group(1)), "address": m.group(2),
                   "date": int(m.group(3)), "body": m.group(4)}
            rows.append(cur)
        elif cur is not None:
            cur["body"] += "\n" + line
    if since:
        rows = [r for r in rows if r["id"] > since]
    return rows


def last_id():
    try:
        return int(open(STATE).read().strip())
    except Exception:
        return None


def save_id(v):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        f.write(str(v))
    os.replace(tmp, STATE)


def send_mail(msg):
    em = EmailMessage()
    em["From"] = CFG["SMTP_FROM"]
    em["To"] = CFG["SMTP_TO"]
    em["Subject"] = f"[SMS转发] {msg['address']}"
    ts = datetime.fromtimestamp(msg["date"] / 1000).strftime("%Y-%m-%d %H:%M:%S")
    em.set_content(f"发件人: {msg['address']}\n时间: {ts}\n\n{msg['body']}\n")
    ctx = ssl.create_default_context()
    with smtplib.SMTP_SSL(CFG["SMTP_HOST"], int(CFG.get("SMTP_PORT", 465)),
                          context=ctx, timeout=30) as s:
        s.login(CFG["SMTP_USERNAME"], CFG["SMTP_PASSWORD"])
        s.send_message(em)


def fetch_and_mail(cur):
    rows = query_sms(cur)
    for r in sorted(rows, key=lambda r: r["id"]):
        try:
            send_mail(r)
            log(f"mailed _id={r['id']} from={r['address']}")
            cur = r["id"]
            save_id(cur)
        except Exception as e:
            log(f"SMTP FAIL _id={r['id']}: {e}")
            break
    return cur


def main():
    log("sms2mail start, env:", ENV_PATH, "poll:", POLL, "s")
    cur = last_id()
    if cur is None:
        # 首次运行：不补发历史，只从当前最新一条之后开始
        rows = query_sms()
        cur = rows[0]["id"] if rows else 0
        save_id(cur)
        log("init cursor at _id=", cur)
    while True:
        try:
            cur = fetch_and_mail(cur)
        except Exception as e:
            log("fetch fail:", e)
        time.sleep(POLL)


if __name__ == "__main__":
    main()
