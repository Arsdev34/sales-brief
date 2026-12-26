# -*- coding: utf-8 -*-
"""Отправка сводки в Telegram и получение chat_id."""
import json, os, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        os.environ[k.strip()] = v.strip()

API = "https://api.telegram.org/bot{token}/{method}"


def send_message(text):
    url = API.format(token=os.environ["TG_TOKEN"], method="sendMessage")
    body = {"chat_id": os.environ["TG_CHAT_ID"], "text": text}
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read())
    if not data.get("ok"):
        raise RuntimeError(f"Telegram error: {data}")
    return data["result"]["message_id"]


def get_chat_id():
    url = API.format(token=os.environ["TG_TOKEN"], method="getUpdates")
    with urllib.request.urlopen(url, timeout=30) as r:
        data = json.loads(r.read())
    seen = set()
    for u in data.get("result", []):
        msg = u.get("message") or {}
        chat = msg.get("chat") or {}
        if chat.get("id") and chat["id"] not in seen:
            seen.add(chat["id"])
            print(f"chat_id = {chat['id']} ({chat.get('type')}, {chat.get('username', '')})")
    if not seen:
        print("Обновлений нет. Открой бота в Telegram и отправь ему /start, потом запусти команду ещё раз.")


if __name__ == "__main__":
    get_chat_id()
