# -*- coding: utf-8 -*-
"""Правила и сигналы. Цифры считает этот код, LLM потом только формулирует текст."""
import csv
from pathlib import Path

AD_SHARE_LIMIT = 0.15      # доля рекламы в выручке выше 15% — сигнал
STOCK_DAYS_LIMIT = 7       # остатка меньше чем на 7 дней продаж — сигнал
ORDERS_DROP_RATIO = 0.8    # заказы упали больше чем на 20% за окно — сигнал

DATA = Path(__file__).resolve().parent.parent / "data" / "sales.csv"


def load_rows(path=DATA):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def build_series(rows):
    series = {}
    for r in rows:
        day, month = (int(x) for x in r["DATE"].split("."))
        series.setdefault(r["SKU"], {"name": r["ТОВАР"], "days": []})["days"].append({
            "key": (month, day),
            "date": r["DATE"],
            "orders": int(r["ЗАКАЗЫ"]),
            "revenue": int(r["ВЫРУЧКА"]),
            "ads": int(r["РЕКЛАМА"]),
            "stock": int(r["ОСТАТОК"]),
        })
    for s in series.values():
        s["days"].sort(key=lambda d: d["key"])
    return series


def pct(x):
    return f"{x * 100:.1f}%"


def find_signals(series):
    signals = []
    for sku, s in series.items():
        d = s["days"]
        first, last = d[0], d[-1]
        rev = sum(x["revenue"] for x in d)
        ads = sum(x["ads"] for x in d)
        avg_share = ads / rev
        last_share = last["ads"] / last["revenue"]
        avg_orders = sum(x["orders"] for x in d) / len(d)
        stock_days = last["stock"] / avg_orders
        order_ratio = last["orders"] / first["orders"]

        if last_share > AD_SHARE_LIMIT or avg_share > AD_SHARE_LIMIT:
            signals.append({
                "sku": sku, "name": s["name"], "type": "Реклама съедает маржу",
                "fact": f"доля рекламы {pct(avg_share)} за 3 дня, вчера {pct(last_share)} при пороге {pct(AD_SHARE_LIMIT)}",
                "advice": "снизить ставки или пересобрать кампанию — реклама дорожает быстрее выручки",
            })
        if stock_days < STOCK_DAYS_LIMIT:
            signals.append({
                "sku": sku, "name": s["name"], "type": "Скоро закончится",
                "fact": f"остатка хватит на {stock_days:.1f} дн. продаж при темпе {avg_orders:.0f} шт/день",
                "advice": "пополнить остаток, пока продажи не просели",
            })
        if order_ratio < ORDERS_DROP_RATIO:
            if last["ads"] > first["ads"]:
                signals.append({
                    "sku": sku, "name": s["name"], "type": "Жжём бюджет без результата",
                    "fact": f"заказы {first['orders']} → {last['orders']} ({'-' + pct(1 - order_ratio)}), реклама {first['ads']} → {last['ads']} руб/день",
                    "advice": "остановить или пересобрать кампанию — бюджет растёт, отдачи нет",
                })
            else:
                signals.append({
                    "sku": sku, "name": s["name"], "type": "Заказы падают",
                    "fact": f"заказы {first['orders']} → {last['orders']} за 3 дня ({'-' + pct(1 - order_ratio)})",
                    "advice": "проверить цену, отзывы и позицию в поиске",
                })
    return signals


if __name__ == "__main__":
    signals = find_signals(build_series(load_rows()))
    print(f"Товаров: 12, сигналов: {len(signals)}\n")
    for i, s in enumerate(signals, 1):
        print(f"{i}. [{s['sku']}] {s['name']} — {s['type']}")
        print(f"   Факт: {s['fact']}")
        print(f"   Совет: {s['advice']}\n")
