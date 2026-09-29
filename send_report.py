# -*- coding: utf-8 -*-
"""
跑完给邮箱发一封汇总（与 1688 那套同一路子）。

没配 SMTP_* 时静默跳过，不算失败——产物本来就在 Actions 构件里。
"""
import datetime
import glob
import os
import smtplib
import ssl
import sys
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

ROOT = os.path.dirname(os.path.abspath(__file__))


def latest_summary():
    cands = sorted(glob.glob(os.path.join(ROOT, "output", "*", "run_summary.txt")))
    if cands:
        return cands[-1]
    p = os.path.join(ROOT, "run_summary.txt")
    return p if os.path.exists(p) else None


def build_body():
    p = latest_summary()
    if not p:
        return ("人民日报周更流水线跑完了，但没找到 run_summary.txt。\n"
                "去 Actions 里看 run.log 与构件。"), None
    with open(p, encoding="utf-8") as fh:
        body = fh.read()
    if os.path.exists(os.path.join(ROOT, "run.log")):
        with open(os.path.join(ROOT, "run.log"), encoding="utf-8", errors="replace") as fh:
            tail = fh.read().splitlines()[-40:]
        body += "\n\n【日志尾部】\n" + "\n".join(tail)
    return body, p


def main():
    host = os.environ.get("SMTP_HOST", "")
    user = os.environ.get("SMTP_USER", "")
    pwd = os.environ.get("SMTP_PASS", "")
    to = os.environ.get("MAIL_TO", "") or user
    if not (host and user and pwd and to):
        print("未配置 SMTP，跳过邮件（产物在 Actions 构件里）")
        return 0

    body, _ = build_body()
    date = datetime.datetime.now().strftime("%Y-%m-%d")
    msg = MIMEMultipart()
    msg["From"] = formataddr((Header("rmrb-picker-cloud", "utf-8").encode(), user))
    msg["To"] = to
    msg["Subject"] = Header("人民日报周更备料 %s" % date, "utf-8").encode()
    msg.attach(MIMEText(body, "plain", "utf-8"))

    ctx = ssl.create_default_context()
    try:
        port = int(os.environ.get("SMTP_PORT", "465"))
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=ctx, timeout=60) as s:
                s.login(user, pwd)
                s.sendmail(user, [to], msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=60) as s:
                s.starttls(context=ctx)
                s.login(user, pwd)
                s.sendmail(user, [to], msg.as_string())
        print("邮件已发给 %s" % to)
        return 0
    except Exception as e:
        print("邮件发送失败：%s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 0   # 邮件失败不影响流水线整体结果


if __name__ == "__main__":
    sys.exit(main())
