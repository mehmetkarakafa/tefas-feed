"""Fetch latest 2 business days of all TEFAS YAT funds into tefas-latest.json."""

from __future__ import annotations

import datetime
import json
import os
import time
import urllib.request

TEFAS_URL = "https://www.tefas.gov.tr/api/funds/fonGnlBlgSiraliGetir"
HEADERS = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Origin": "https://www.tefas.gov.tr",
    "Referer": "https://www.tefas.gov.tr/tr/fon-karsilastirma",
}


def fetch_day(date_yyyymmdd: str) -> list[dict]:
    payload = {
        "fonTipi": "YAT",
        "fonKodu": None,
        "aramaMetni": None,
        "fonTurKod": None,
        "fonGrubu": None,
        "sfonTurKod": None,
        "fonTurAciklama": None,
        "kurucuKod": None,
        "basTarih": date_yyyymmdd,
        "bitTarih": date_yyyymmdd,
        "basSira": 1,
        "bitSira": 100000,
        "dil": "TR",
        "sFonTurKod": "",
        "fonKod": "",
        "fonGrup": "",
        "fonUnvanTip": "",
    }
    req = urllib.request.Request(
        TEFAS_URL, data=json.dumps(payload).encode("utf-8"), headers=HEADERS
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                rows = body.get("resultList") or []
                return rows if isinstance(rows, list) else []
        except Exception as exc:
            if attempt == 2:
                print(f"[WARN] {date_yyyymmdd} failed: {exc}")
                return []
            time.sleep(1.5 * (2 ** attempt))
    return []


def main() -> int:
    # Turkey is UTC+3
    now_tr = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))
    today = now_tr.date()

    days_found: list[tuple[str, list[dict]]] = []
    for offset in range(12):
        d = today - datetime.timedelta(days=offset)
        if d.weekday() >= 5:  # skip Saturday/Sunday
            continue
        ymd = d.strftime("%Y%m%d")
        rows = fetch_day(ymd)
        if rows:
            iso = rows[0].get("tarih") or d.strftime("%Y-%m-%d")
            days_found.append((iso, rows))
            print(f"Found {len(rows)} funds for {iso}")
            if len(days_found) >= 2:
                break

    if not days_found:
        raise RuntimeError("Could not fetch any TEFAS fund data in the last 12 days.")

    latest_date, latest_rows = days_found[0]
    prev_date = days_found[1][0] if len(days_found) > 1 else latest_date
    prev_rows = days_found[1][1] if len(days_found) > 1 else []

    prev_map: dict[str, float] = {}
    for r in prev_rows:
        code = str(r.get("fonKodu") or "").strip().upper()
        price = r.get("fiyat")
        if code and isinstance(price, (int, float)) and price > 0:
            prev_map[code] = float(price)

    funds: list[dict] = []
    for r in latest_rows:
        code = str(r.get("fonKodu") or "").strip().upper()
        name = str(r.get("fonUnvan") or "").strip()
        price = r.get("fiyat")
        if not code or not isinstance(price, (int, float)) or price <= 0:
            continue
        p = float(price)
        pp = prev_map.get(code, p)
        daily_pct = ((p - pp) / pp) * 100.0 if pp > 0 else 0.0
        aum = float(r.get("portfoyBuyukluk") or 0.0)
        investors = int(r.get("kisiSayisi") or 0)
        funds.append(
            {
                "c": code,
                "n": name,
                "p": round(p, 6),
                "pp": round(pp, 6),
                "d": round(daily_pct, 4),
                "a": round(aum, 0),
                "i": investors,
            }
        )

    funds.sort(key=lambda x: x["c"])

    out = {
        "updatedAt": now_tr.isoformat(timespec="seconds"),
        "date": latest_date,
        "prevDate": prev_date,
        "count": len(funds),
        "funds": funds,
    }

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tefas-latest.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote {len(funds)} funds to {out_path} ({os.path.getsize(out_path)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
