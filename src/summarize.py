# -*- coding: utf-8 -*-
"""Расчёт сигналов по продажам и подготовка текста сводки."""
import csv, json, os, statistics, urllib.request
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "sales.csv"

ADS_LIMIT = 15.0   # порог доли рекламы в выручке, %
STOCK_DAYS = 7     # порог "скоро закончится", дней
DROP_LIMIT = 30.0  # порог падения заказов, %
JUMP_LIMIT = 50.0  # порог роста заказов, %
STOCK_MAX = 45     # порог затоваривания, дней


def load_data(path=DATA):
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if not (r.get("SKU") or "").strip():
                continue
            d_, m_ = r["DATE"].strip().split("."); r["date"] = (int(m_), int(d_))
            for k in ("ЗАКАЗЫ", "ВЫРУЧКА", "РЕКЛАМА", "ОСТАТОК"):
                r[k] = float(r[k] or 0)
            rows.append(r)
    return rows


def analyze(rows):
    by_sku = {}
    for r in rows:
        by_sku.setdefault(r["SKU"], []).append(r)

    out = []
    for sku, rs in by_sku.items():
        rs.sort(key=lambda x: x["date"])
        name = rs[-1]["ТОВАР"].strip()
        last = rs[-1]
        prev = rs[-4:-1] if len(rs) >= 4 else []

        o_prev = statistics.mean(r["ЗАКАЗЫ"] for r in prev) if prev else 0.0
        a_prev = statistics.mean(r["РЕКЛАМА"] for r in prev) if prev else 0.0
        l3 = rs[-3:]
        o3 = statistics.mean(r["ЗАКАЗЫ"] for r in l3)
        rev3 = sum(r["ВЫРУЧКА"] for r in l3) or 1.0
        adv3 = sum(r["РЕКЛАМА"] for r in l3)
        share3 = adv3 / rev3 * 100.0
        rev_y = last["ВЫРУЧКА"] or 1.0
        share_y = last["РЕКЛАМА"] / rev_y * 100.0
        days_left = (last["ОСТАТОК"] / o3) if o3 > 0 else float("inf")
        drop_pct = ((last["ЗАКАЗЫ"] - o_prev) / o_prev * 100.0) if o_prev > 0 else 0.0
        jump_pct = drop_pct

        def add(sig, fact, tip, prio):
            out.append({"prio": prio, "sku": sku, "name": name, "sig": sig,
                        "fact": fact, "tip": tip})

        if o3 > 0 and days_left < STOCK_DAYS:
            add("Скоро закончится",
                f"остатка хватит на {days_left:.1f} дн. продаж при темпе {o3:.0f} шт/день",
                "пополнить остаток, пока продажи не просели", 1)
        if o_prev > 0 and drop_pct <= -DROP_LIMIT and last["РЕКЛАМА"] > 0 and last["РЕКЛАМА"] >= a_prev * 0.95:
            add("Жжём бюджет без результата",
                f"заказы {o_prev:.0f} → {last['ЗАКАЗЫ']:.0f} ({drop_pct:+.1f}%), "
                f"реклама {a_prev:.0f} → {last['РЕКЛАМА']:.0f} руб/день",
                "остановить или пересобрать кампанию — бюджет растёт, отдачи нет", 2)
        if share_y >= ADS_LIMIT or share3 >= ADS_LIMIT:
            add("Реклама съедает маржу",
                f"доля рекламы {share3:.1f}% за 3 дня, вчера {share_y:.1f}% "
                f"при пороге {ADS_LIMIT:.1f}%",
                "снизить ставки или пересобрать кампанию — реклама дорожает быстрее выручки", 3)
        if o_prev > 0 and drop_pct <= -DROP_LIMIT and last["РЕКЛАМА"] < a_prev * 0.95:
            add("Провал по заказам",
                f"заказы {o_prev:.0f} → {last['ЗАКАЗЫ']:.0f} ({drop_pct:+.1f}%)",
                "проверить цену, карточку и конкурентов — трафик есть, конверсии нет", 4)
        if o3 == 0 and last["ОСТАТОК"] > 0:
            add("Мёртвый товар",
                f"за 3 дня ноль заказов, остаток {last['ОСТАТОК']:.0f} шт",
                "запустить акцию или вывести товар с рынка", 5)
        if o3 > 0 and days_left > STOCK_MAX:
            add("Затоваривание",
                f"при темпе {o3:.0f} шт/день остаток растянется на {days_left:.0f} дн.",
                "снизить закупку, разгрузить склад промо", 6)
        if o_prev > 0 and jump_pct >= JUMP_LIMIT:
            add("Резкий рост",
                f"заказы {o_prev:.0f} → {last['ЗАКАЗЫ']:.0f} ({jump_pct:+.1f}%), "
                f"выручка за день {last['ВЫРУЧКА']:.0f} руб",
                "проверить остаток и поднять ставки — товар в росте", 7)

    out.sort(key=lambda s: s["prio"])
    return out


def totals(rows):
    by_date = {}
    for r in rows:
        d = by_date.setdefault(r["DATE"], {"rev": 0.0, "ord": 0.0, "adv": 0.0})
        d["rev"] += r["ВЫРУЧКА"]; d["ord"] += r["ЗАКАЗЫ"]; d["adv"] += r["РЕКЛАМА"]
    last_date = max(by_date, key=lambda d: tuple(int(x) for x in reversed(d.split("."))))
    return last_date, by_date[last_date]


def format_report(signals, rows):
    last_date, t = totals(rows)
    lines = [f"Продажи за {last_date}: выручка {t['rev']:.0f} руб, "
             f"заказов {t['ord']:.0f}, рекламы {t['adv']:.0f} руб. Сигналов: {len(signals)}"]
    for i, s in enumerate(signals, 1):
        lines.append(f"\n{i}. [{s['sku']}] {s['name']} — {s['sig']}")
        lines.append(f"Факт: {s['fact']}")
        lines.append(f"Совет: {s['tip']}")
    return "\n".join(lines)


def llm_polish(text):
    key = os.environ.get("YC_API_KEY")
    folder = os.environ.get("YC_FOLDER_ID")
    model = os.environ.get("YC_MODEL", "yandexgpt-lite/latest")
    if not key or not folder:
        return None
    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
    body = {
        "modelUri": f"gpt://{folder}/{model}",
        "completionOptions": {"temperature": 0.3, "maxTokens": 1200},
        "messages": [
            {"role": "system",
             "text": "Ты ассистент менеджера маркетплейса. Перепиши сводку кратко "
                        "и по делу, сохрани все числа, порядок и структуру пунктов. "
                        "Новых фактов не добавляй. Верни только текст сводки."},
            {"role": "user", "text": text},
        ],
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Api-Key {key}", "x-folder-id": folder})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        return data["result"]["alternatives"][0]["message"]["text"]
    except Exception:
        return None


