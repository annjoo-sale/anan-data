#!/usr/bin/env python3
"""每天把安居網站商品整理成 anan-data.json，給網站「問安安」直接讀（只讀公開資料）。

items：全站每件 {t 標題, u 網址, i 圖, p 價格, v 品牌, k 商品類型, s 銷量, c 原價}
另外「問安安會追問規格的品類」多帶 m（規格表）和 vt（款式名）。
"""
import json, sys, time, re, gzip, concurrent.futures as cf, urllib.request
from bs4 import BeautifulSoup

SITE = "https://www.annjoo.tw"
UA = {"User-Agent": "Mozilla/5.0 (annjoo anan-data builder)"}
# 問安安追問要用規格的品類（含 11-26 改名後的新名稱）
SPEC_TYPES = {"熱水器", "熱水器配件", "油煙機", "馬桶", "智慧馬桶", "電腦馬桶蓋", "馬桶蓋",
              "飲水機", "淨水器", "淨水耗材", "氣泡水機", "洗碗機", "瓦斯爐", "IH感應爐", "電陶爐",
              "爐具配件", "感應爐", "RO飲水器", "淨水機"}


def get(url, tries=10):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(2 * (k + 1))


def ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


def map_p(p):
    fi = p.get("featured_image")
    if isinstance(fi, dict):
        fi = fi.get("grande") or fi.get("large") or fi.get("medium") or fi.get("original") or ""
    return {"t": p.get("title") or "", "u": "/products/" + str(p.get("handle") or p.get("id")),
            "i": fi or "", "p": p.get("first_variant_price") or p.get("cheapest_variant_price") or "",
            "v": p.get("vendor") or "", "k": p.get("product_type") or "",
            "s": int(p.get("total_sold") or 0), "c": float(p.get("first_variant_compare_at_price") or 0) or 0}


def spec_rows(j):
    m = {}
    for o in j.get("other_descriptions") or []:
        for tr in BeautifulSoup(str(o.get("body_html") or ""), "lxml").find_all("tr"):
            c = tr.find_all(["th", "td"])
            if len(c) >= 2:
                k, v = re.sub(r"\s+", "", c[0].get_text()), ws(c[1].get_text())
                if k and v and k not in m:
                    m[k] = v
    return m


def detail(it):
    try:
        j = get(SITE + it["u"] + ".json")
        it["m"] = spec_rows(j)
        it["vt"] = "、".join(x for x in (v.get("title") or "" for v in j.get("variants") or []) if x and x != "Default Title")
    except Exception:
        it["m"], it["vt"], it["err"] = {}, "", 1
    return it


def main(out="anan-data.json"):
    t0 = time.time(); items, page = [], 1
    while True:
        arr = get(f"{SITE}/zh-TW/collections/all/search_products.json?per=200&page={page}").get("products") or []
        items += [map_p(p) for p in arr]
        if len(arr) < 200 or page >= 200:
            break
        page += 1
    seen, uniq = set(), []
    for it in items:
        if it["u"] not in seen:
            seen.add(it["u"]); uniq.append(it)
    items = uniq
    need = [it for it in items if it["k"] in SPEC_TYPES]
    print(f"清單 {len(items)} 件，要抓規格 {len(need)} 件，{time.time()-t0:.0f} 秒", flush=True)
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(detail, need))
    errs = sum(1 for x in need if x.get("err"))
    if len(items) < 1000 or errs > max(20, len(need) * 0.1):
        print(f"資料不完整（{len(items)} 件，{errs} 件失敗），不更新檔案"); sys.exit(1)
    s = json.dumps({"v": 1, "ts": time.strftime("%Y-%m-%d %H:%M"), "n": len(items), "items": items},
                   ensure_ascii=False, separators=(",", ":"))
    open(out, "w", encoding="utf-8").write(s)
    print(f"完成 {len(items)} 件（規格 {len(need)} 件，失敗 {errs}），{len(s)/1e6:.2f} MB，壓縮後約 {len(gzip.compress(s.encode()))/1e6:.2f} MB，{time.time()-t0:.0f} 秒")


if __name__ == "__main__":
    main(*sys.argv[1:])
