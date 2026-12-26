# -*- coding: utf-8 -*-
"""Точка входа: превью сводки в консоль или отправка в Telegram (--send)."""
import os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from summarize import load_data, analyze, format_report, llm_polish  # noqa: E402


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main():
    load_env()
    send = "--send" in sys.argv
    rows = load_data()
    signals = analyze(rows)
    report = format_report(signals, rows)

    polished = llm_polish(report)
    if polished:
        print(polished)
    else:
        print("[fallback] LLM недоступна, показываю сырой расчёт:\n")
        print(report)

    (ROOT / "data" / "report.txt").write_text(polished or report, encoding="utf-8")

    if send:
        if not os.environ.get("TG_CHAT_ID"):
            print("\nTG_CHAT_ID не задан — отправка отменена. Впишите chat_id в .env")
            sys.exit(1)
        import telegram
        telegram.send_message(polished or report)
        print("\nОтправлено в Telegram")


if __name__ == "__main__":
    main()
