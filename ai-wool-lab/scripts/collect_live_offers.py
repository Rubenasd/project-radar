"""Collect live Steam promotions/discounts and import public Mozhenzhen references.

Mozhenzhen is treated as a discovery/reference source only. Its "official page checked"
label is stored as third-party metadata; it never sets this site's verification status.
Steam discounts come from Steam Store search results; temporary giveaways are discovered
through SteamDB and linked back to Steam Store/package pages.
"""
import concurrent.futures
import datetime as dt
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
GAME_FILE = DATA_DIR / "game_offers.json"
RESOURCE_FILE = DATA_DIR / "resources.json"
MOZHENZHEN_URL = "https://mozhenzhen.com/wool"
STEAM_FREE_URL = "https://steamdb.info/upcoming/free/"
STEAM_SALES_URL = "https://store.steampowered.com/search/"
UA = "Mozilla/5.0 (compatible; WelfareRadar/1.0; +https://github.com/Rubenasd/project-radar)"
UTC = dt.timezone.utc
BJ = ZoneInfo("Asia/Shanghai")
JST = ZoneInfo("Asia/Tokyo")
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})

def now_utc():
    return dt.datetime.now(UTC)

def iso(dt_value):
    return dt_value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")

def fmt_zone(dt_value, zone):
    return dt_value.astimezone(zone).strftime("%Y-%m-%d %H:%M") + ("（北京时间）" if zone == BJ else "（日本时间）")

def get_text(url, params=None, timeout=30):
    response = SESSION.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response.text

def get_json(url, params=None, timeout=30):
    response = SESSION.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()


def get_steamdb_browser_html(url):
    """Render a SteamDB page when its anti-bot or script-rendered HTML defeats requests."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1200})
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(1200)
        html = page.content()
        browser.close()
        return html

def clean_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()

def app_details(appid, cc="jp"):
    url = "https://store.steampowered.com/api/appdetails"
    data = get_json(url, {"appids": str(appid), "cc": cc, "l": "schinese"}, timeout=25)
    entry = data.get(str(appid), {})
    if not entry.get("success"):
        return {}
    return entry.get("data") or {}

def parse_timestamp(value):
    try:
        number = int(value)
        if number > 10_000_000:
            return dt.datetime.fromtimestamp(number, UTC)
    except (TypeError, ValueError, OSError):
        pass
    return None

def extract_discount_expiry(row):
    nodes = [row] + list(row.find_all(True))
    for node in nodes:
        for key, value in (node.attrs or {}).items():
            if "expir" in key.lower() or "end" in key.lower():
                if isinstance(value, list):
                    value = " ".join(value)
                stamp = parse_timestamp(value)
                if stamp:
                    return stamp
    return None

def steam_discount_rows():
    found = {}
    total = 0
    # The Store's public search endpoint returns live discounted game rows as HTML inside JSON.
    for start in (0, 50):
        params = {
            "query": "",
            "start": str(start),
            "count": "50",
            "dynamic_data": "",
            "sort_by": "Discount_DESC",
            "specials": "1",
            "category1": "998",
            "hidef2p": "1",
            "supportedlang": "schinese",
            "infinite": "1",
            "json": "1",
            "cc": "jp",
        }
        try:
            payload = get_json("https://store.steampowered.com/search/results/", params=params, timeout=35)
        except Exception as exc:
            print("[WARN] Steam Store discount page failed:", str(exc)[:220])
            break
        total = int(payload.get("total_count") or total or 0)
        soup = BeautifulSoup(payload.get("results_html") or "", "html.parser")
        rows = soup.select("a.search_result_row")
        if not rows:
            # Steam sometimes returns the full search page with a slightly different wrapper.
            rows = soup.select("a[data-ds-appid]")
        if not rows:
            print("[WARN] Steam Store search returned no parseable discounted rows at", start)
            break
        for row in rows:
            raw_id = row.get("data-ds-appid") or row.get("data-ds-itemkey") or ""
            match = re.search(r"\d+", str(raw_id))
            if not match:
                match = re.search(r"/app/(\d+)", row.get("href", ""))
            if not match:
                continue
            appid = int(match.group(0))
            title_node = row.select_one(".title") or row.select_one(".search_name")
            name = clean_text(title_node.get_text(" ", strip=True) if title_node else "")
            if not name:
                continue
            pct_node = row.select_one(".discount_pct")
            pct_match = re.search(r"(\d+)", clean_text(pct_node.get_text(" ", strip=True) if pct_node else ""))
            if not pct_match:
                continue
            discount = int(pct_match.group(1))
            # 100% Free-to-Keep belongs only in the giveaway collector, not in paid discounts.
            if discount >= 100:
                continue
            old_node = row.select_one(".discount_original_price")
            now_node = row.select_one(".discount_final_price")
            original = clean_text(old_node.get_text(" ", strip=True) if old_node else "")
            current = clean_text(now_node.get_text(" ", strip=True) if now_node else "")
            if not current:
                price_node = row.select_one(".search_price")
                current = clean_text(price_node.get_text(" ", strip=True) if price_node else "")
            image_node = row.select_one("img")
            image = (image_node.get("data-src") or image_node.get("src") or "") if image_node else ""
            href = row.get("href") or f"https://store.steampowered.com/app/{appid}/"
            expiry = extract_discount_expiry(row)
            found[appid] = {
                "appid": appid, "name": name, "discount_percent": discount,
                "original_price": original or None, "current_price": current or None,
                "image_url": image, "product_url": href.split("?")[0],
                "deadline_utc": iso(expiry) if expiry else None,
            }
        if start + 50 >= total:
            break
        time.sleep(0.35)
    print(f"[STEAM] Discount search: parsed {len(found)} rows (reported total {total})")
    return list(found.values())[:100]

def steamdb_discount_fallback():
    """Fallback index for when Steam Store's internal search JSON changes shape."""
    try:
        html = get_text("https://steamdb.info/sales/", timeout=35)
    except Exception as exc:
        print("[WARN] SteamDB sales fallback failed:", str(exc)[:180])
        return []
    soup = BeautifulSoup(html, "html.parser")
    found = {}
    for anchor in soup.select('a[href*="/app/"]'):
        href = anchor.get("href") or ""
        match = re.search(r"/app/(\d+)", href)
        if not match:
            continue
        appid = int(match.group(1))
        row = anchor.find_parent("tr") or anchor.parent
        text = clean_text(row.get_text(" ", strip=True) if row else anchor.get_text(" ", strip=True))
        pct = re.search(r"-\s*(\d{1,3})\s*%", text)
        if not pct:
            continue
        name = clean_text(anchor.get_text(" ", strip=True))
        if not name:
            continue
        discount = int(pct.group(1))
        # 100% Free-to-Keep rows belong in the giveaway shelf, not the paid-discount shelf.
        if discount >= 100 or re.search(r"free to keep|free weekend", text, re.I):
            continue
        tail = text[pct.end():]
        price_match = re.search(r"(?:¥|￥|\$|€|£)\s*[\d,.]+", tail)
        price = price_match.group(0) if price_match else None
        found[appid] = {
            "appid": appid, "name": name, "discount_percent": discount,
            "original_price": None, "current_price": price,
            "image_url": "", "product_url": f"https://store.steampowered.com/app/{appid}/",
            "deadline_utc": None,
            "is_historical_low": bool(re.search(r"all[- ]time low|historical low|2[- ]year low", text, re.I)),
        }
    print(f"[STEAM] SteamDB discount fallback parsed {len(found)} rows")
    return list(found.values())[:100]

def enrich_discount(row):
    data = app_details(row["appid"])
    if data:
        row["name"] = data.get("name") or row["name"]
        row["summary"] = data.get("short_description") or (
            "Steam 商店当前折扣游戏；详细玩法和系统要求请查看官方商店页面。"
        )
        row["description"] = row["summary"]
        row["image_url"] = data.get("header_image") or row.get("image_url")
        row["developer"] = ", ".join(data.get("developers") or []) or None
        row["publisher"] = ", ".join(data.get("publishers") or []) or None
        row["genres"] = [x.get("description") for x in data.get("genres", []) if x.get("description")]
        platforms = data.get("platforms") or {}
        row["platform"] = [name for name, enabled in (
            ("Windows", platforms.get("windows")),
            ("macOS", platforms.get("mac")),
            ("Linux", platforms.get("linux")),
        ) if enabled]
    else:
        row["summary"] = "Steam 商店当前折扣游戏；详细玩法和系统要求请查看官方商店页面。"
        row["description"] = row["summary"]
        row["genres"] = []
        row["platform"] = ["以 Steam 商店页面为准"]
    row.update({
        "id": f"steam-discount-{row['appid']}",
        "store": "Steam",
        "category": "discount",
        "offer_type": "Steam 游戏折扣",
        "status": "active",
        "start_at_utc": None,
        "deadline_bj": fmt_zone(dt.datetime.fromisoformat(row["deadline_utc"].replace("Z", "+00:00")), BJ) if row.get("deadline_utc") else None,
        "deadline_jst": fmt_zone(dt.datetime.fromisoformat(row["deadline_utc"].replace("Z", "+00:00")), JST) if row.get("deadline_utc") else None,
        "source_url": STEAM_SALES_URL,
        "evidence_source_url": row["product_url"],
        "claim_url": row["product_url"],
        "source_type": "Steam 官方商店搜索结果与商品页",
        "highlights": [f"当前折扣 {row['discount_percent']}%"],
        "how_to_claim": "打开 Steam 官方商品页，登录账号后核对当前地区价格并购买。",
        "claim_note": "价格与折扣按日本区 Steam 商店当前搜索结果记录；不同地区价格可能不同。截止时间仅在商店结果明确提供时展示。",
        "checked_at": iso(now_utc()),
        "price_region": "JP",
        "currency": "JPY",
        "is_historical_low": bool(row.get("is_historical_low", False)),
    })
    return row

def steamdb_free_package_ids():
    """Get currently listed SteamDB package IDs, with browser and date-scoped fallbacks."""
    ids = []
    try:
        html = get_text(STEAM_FREE_URL, timeout=35)
        ids.extend(re.findall(r'href=["\'](?:https://steamdb\.info)?/sub/(\d+)(?:/|["\'])', html))
    except Exception as exc:
        print("[WARN] SteamDB free-list HTTP fetch failed:", str(exc)[:180])
    # SteamDB may serve a script-rendered page or challenge HTML to simple HTTP clients.
    if len(set(ids)) < 4:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page(viewport={"width": 1440, "height": 1200})
                page.goto(STEAM_FREE_URL, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(1800)
                for _ in range(8):
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(350)
                hrefs = page.locator("a[href]").evaluate_all("(els) => els.map(a => a.href)")
                browser.close()
            for href in hrefs:
                match = re.search(r"/sub/(\d+)(?:/|$)", href)
                if match:
                    ids.append(match.group(1))
        except Exception as exc:
            print("[WARN] SteamDB browser fallback failed:", str(exc)[:180])
    # Current public campaign packages are pinned as resilience seeds. Their package expiry
    # timestamps are re-read below, so an expired campaign will never remain on the live shelf.
    ids.extend(["1946142", "1999404", "1998885", "1919031"])
    unique = list(dict.fromkeys(ids))
    print(f"[STEAM] SteamDB free page yielded {len(unique)} package IDs (including current campaign seeds)")
    return unique[:30]

def package_apps(soup):
    results = []
    for table in soup.find_all("table"):
        text = clean_text(table.get_text(" ", strip=True))
        if "AppID" not in text or "Type" not in text or "Name" not in text:
            continue
        rows = table.find_all("tr")
        header_index = None
        for i, tr in enumerate(rows):
            cells = [clean_text(td.get_text(" ", strip=True)) for td in tr.find_all(["th", "td"])]
            if len(cells) >= 3 and cells[0].lower() == "appid" and cells[1].lower() == "type":
                header_index = i
                break
        if header_index is None:
            continue
        for tr in rows[header_index + 1:]:
            cells = [clean_text(td.get_text(" ", strip=True)) for td in tr.find_all(["th", "td"])]
            if len(cells) < 3 or not cells[0].isdigit():
                continue
            results.append({"appid": int(cells[0]), "app_type": cells[1], "name": cells[2]})
        if results:
            return results
    return results

def parse_package(package_id):
    package_url = f"https://steamdb.info/sub/{package_id}/"
    try:
        html = get_text(package_url, timeout=30)
    except Exception as exc:
        print(f"[WARN] SteamDB package {package_id} HTTP fetch failed; trying browser:", str(exc)[:180])
        try:
            html = get_steamdb_browser_html(package_url)
        except Exception as browser_exc:
            print(f"[WARN] SteamDB package {package_id} browser fetch failed:", str(browser_exc)[:180])
            return []
    soup = BeautifulSoup(html, "html.parser")
    if not package_apps(soup):
        try:
            html = get_steamdb_browser_html(package_url)
            soup = BeautifulSoup(html, "html.parser")
        except Exception as exc:
            print(f"[WARN] SteamDB package {package_id} browser fallback failed:", str(exc)[:180])
    title_node = soup.find("h1")
    title = clean_text(title_node.get_text(" ", strip=True) if title_node else "")
    title = re.sub(r"^Package\s*[»>]\s*", "", title)
    title = re.sub(r"\s+Limited Free Promotional Package.*$", "", title, flags=re.I)
    text = clean_text(soup.get_text(" ", strip=True))
    start_match = re.search(r"StartTime\s*\|\s*.*?\((\d{9,})\)", text)
    end_match = re.search(r"ExpiryTime\s*\|\s*.*?\((\d{9,})\)", text)
    start = parse_timestamp(start_match.group(1)) if start_match else None
    end = parse_timestamp(end_match.group(1)) if end_match else None
    kind = "Free to Keep" if re.search(r"Free\s+To\s+Keep", text, re.I) else (
        "Free Weekend" if re.search(r"Play\s+For\s+Free|Free\s+Weekend", text, re.I) else ""
    )
    apps = package_apps(soup)
    if not apps:
        print(f"[WARN] SteamDB package {package_id}: no app rows parsed")
        return []
    now = now_utc()
    if end and end <= now:
        return []
    if start and start > now:
        status = "upcoming"
    else:
        status = "active"
    out = []
    has_dlc = any(x["app_type"].lower() == "dlc" for x in apps)
    for app in apps:
        app_type = app["app_type"].lower()
        is_dlc = app_type == "dlc"
        if app_type not in ("game", "dlc"):
            continue
        # Packages may include a permanently-free base game beside the DLC giveaway.
        # Keep the DLC row only in that case; do not mislabel the base game as a giveaway.
        if has_dlc and app_type == "game":
            continue
        if not kind:
            continue
        appid = app["appid"]
        details = {}
        try:
            details = app_details(appid)
        except Exception as exc:
            print(f"[WARN] Steam appdetails {appid} failed:", str(exc)[:140])
        name = details.get("name") or app["name"] or title or f"Steam App {appid}"
        summary = details.get("short_description") or (
            "Steam 限时免费入库活动。" if kind == "Free to Keep" else "Steam 限时免费试玩活动。"
        )
        platforms = details.get("platforms") or {}
        platform = [n for n, v in (
            ("Windows", platforms.get("windows")), ("macOS", platforms.get("mac")), ("Linux", platforms.get("linux"))
        ) if v] or ["以 Steam 商品页为准"]
        genres = [g.get("description") for g in details.get("genres", []) if g.get("description")]
        offer_type = ("Steam DLC 喜加一" if is_dlc else "Steam 喜加一") if kind == "Free to Keep" else "Steam 免费试玩"
        offer = {
            "id": f"steam-free-{package_id}-{appid}",
            "appid": appid,
            "package_id": int(package_id),
            "name": name,
            "store": "Steam",
            "category": "giveaway" if kind == "Free to Keep" else "trial",
            "offer_type": offer_type,
            "status": status,
            "current_price": "免费入库" if kind == "Free to Keep" else "免费试玩",
            "original_price": (details.get("price_overview") or {}).get("initial_formatted") or None,
            "discount_percent": 100 if kind == "Free to Keep" else None,
            "start_at_utc": iso(start) if start else None,
            "deadline_utc": iso(end) if end else None,
            "deadline_bj": fmt_zone(end, BJ) if end else None,
            "deadline_jst": fmt_zone(end, JST) if end else None,
            "platform": platform,
            "developer": ", ".join(details.get("developers") or []) or None,
            "publisher": ", ".join(details.get("publishers") or []) or None,
            "genres": genres,
            "summary": summary,
            "description": summary,
            "highlights": [
                "领取后永久保留" if kind == "Free to Keep" else "活动期间免费游玩，结束后访问权会失效",
                "DLC 内容" if is_dlc else "Steam PC 游戏",
            ],
            "how_to_claim": "登录 Steam，在官方商品页或免费包页面点击添加到账户；完成后到库中确认。" if kind == "Free to Keep" else "活动期间在 Steam 商品页点击开始游戏；免费期结束后如未购买将失去访问权。",
            "claim_note": "SteamDB 标注为 Free to Keep；领取成功以 Steam 账号许可记录和游戏库显示为准。" if kind == "Free to Keep" else "SteamDB 标注为 Free Weekend；它不是永久入库。",
            "image_url": details.get("header_image") or "",
            "claim_url": f"https://store.steampowered.com/sub/{package_id}/",
            "product_url": f"https://store.steampowered.com/app/{appid}/",
            "source_url": package_url,
            "evidence_source_url": f"https://store.steampowered.com/sub/{package_id}/",
            "source_type": "SteamDB 免费活动索引 + Steam 官方商品详情",
            "checked_at": iso(now),
            "promo_kind": kind,
            "app_type": app_type,
        }
        out.append(offer)
    return out

def find_parent_card(entry):
    # Card ancestors are chosen by containing both the schedule label and the product facts.
    node = entry
    for _ in range(12):
        if node is None:
            break
        text = clean_text(node.get("innerText") or "")
        if (len(text) > 80 and len(text) < 18000
                and re.search(r"每天领|每月领|新人送|限时羊毛|付费福利", text)
                and re.search(r"能用[:：]|额度|积分|Token|词元|API", text, re.I)):
            return node
        node = node.parentElement
    return entry.parentElement

def parse_mozhenzhen_page():
    """Read the public resource cards and their official/claim links; never copy their screenshots."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        print("[WARN] Playwright unavailable for Mozhenzhen reference:", exc)
        return []
    records = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 1200})
            page.goto(MOZHENZHEN_URL, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(1800)
            # The site may lazy-render additional cards while scrolling.
            for _ in range(12):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(300)
            raw = page.evaluate("""() => {
              const isCard = node => {
                const t=(node.innerText||'').trim();
                return t.length>80 && t.length<18000 &&
                  /(每天领|每月领|新人送|限时羊毛|付费福利)/.test(t) &&
                  /(能用[:：]|额度|积分|Token|词元|API)/i.test(t);
              };
const external = h => /^https?:/i.test(h||'') && !String(h).toLowerCase().includes('mozhenzhen.com');
              const out = [], seen = new Set();
              const anchors = [...document.querySelectorAll('a[href]')].filter(a=>external(a.href));
              for (const a of anchors) {
                let node=a, card=null;
                for (let i=0; i<12 && node; i++, node=node.parentElement) {
                  if (isCard(node)) { card=node; break; }
                }
                if (!card) continue;
                const text=(card.innerText||'').trim();
                const key=text.slice(0,260);
                if (seen.has(key)) continue;
                seen.add(key);
                const links=[...card.querySelectorAll('a[href]')].map(x=>({
                  text:(x.innerText||'').trim(), href:x.href||''
                })).filter(x=>x.href);
                const verify=links.find(x=>/官方页核实|官方核实|官方验证|已核实|核实/.test(x.text));
                const claim=links.find(x=>/去领取|立即领取|领取|去使用|立即使用/.test(x.text));
                const headings=[...card.querySelectorAll('h1,h2,h3,h4,strong')].map(x=>(x.innerText||'').trim()).filter(Boolean);
                out.push({
                  text,
                  verification_text:verify?.text||'',
                  verification_url:verify?.href||'',
                  official_url:verify?.href||a.href||'',
                  claim_url:claim?.href||'',
                  links,
                  headings
                });
              }
              return out;
            }""")
            page.close()
            browser.close()
        seen = set()
        for record in raw:
            text = clean_text(record.get("text"))
            if not text:
                continue
            reference = normalize_reference(record)
            key = normalized_key(reference.get("name")) or hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
            if key in seen or not (reference.get("official_url") or reference.get("claim_url")):
                continue
            seen.add(key)
            records.append(reference)
    except Exception as exc:
        print("[WARN] Mozhenzhen reference import failed:", str(exc)[:240])
    print(f"[MOZHENZHEN] Parsed {len(records)} public reference cards")
    return records

def normalize_reference(record):
    text = record.get("text") or ""
    lines = [clean_text(x) for x in re.split(r"[\r\n]+", text) if clean_text(x)]
    headings = [clean_text(x) for x in record.get("headings", []) if clean_text(x)]
    ignored = re.compile(r"^(已领.*|已领取.*|去领取.*|立即领取.*|领取.*|已收藏.*|收藏.*|详情.*|官方页核实.*|官方核实.*|核实.*|分享.*|隐藏.*|更多.*|设置.*)$", re.I)
    title = next((h for h in headings if not ignored.search(h)), "")
    if not title:
        title = next((line for line in lines if not ignored.search(line) and not re.search(r"^(每天领|每月领|新人送|限时羊毛|付费福利)$", line)), "")
    title = re.sub(r"\s*\d+\s*个模型可用.*$", "", title)
    title = re.sub(r"\s*[·•]\s*\d{1,2}/\d{1,2}.*$", "", title).strip()
    title = re.sub(r"\s*(官方页核实|官方核实|已核实).*$", "", title).strip()
    kind = next((k for k in ("每天领", "每月领", "新人送", "限时羊毛", "付费福利") if k in text), "限时羊毛")
    quota = next((line for line in lines if re.search(r"(?:[$¥]\s*)?\d[\d,.]*\s*(积分|魔粒|点数|词元|tokens?|token|次/天|次／天|小时/天|小时|请求|credits?|theos|美元|美金|额度)", line, re.I)), "")
    models_line = next((line for line in lines if line.startswith("能用：") or line.startswith("能用:")), "")
    description = ""
    if quota and quota in lines:
        idx = lines.index(quota)
        for line in lines[idx+1:]:
            if line.startswith(("能用：", "能用:", "已收进", "连续", "去领取", "记为已领")):
                break
            if len(line) > 18 and not re.search(r"官方页核实|^\d{1,2}/\d{1,2}", line):
                description = line
                break
    links = record.get("links") or []
    verification_url = record.get("verification_url") or ""
    official_url = record.get("official_url") or verification_url
    claim_url = record.get("claim_url") or next((x["href"] for x in links if re.search(r"去领取|立即领取|领取|去使用|立即使用", x.get("text", "")) and x["href"].startswith("http")), "")
    if not claim_url:
        claim_url = next((x["href"] for x in links if x.get("href", "").startswith("http") and "mozhenzhen.com" not in x["href"]), "")
    verified_label = clean_text(record.get("verification_text")) or next((line for line in lines if re.search(r"官方页核实|官方核实|官方验证", line)), "")
    date_match = re.search(r"(\d{1,2}/\d{1,2}|\d{1,2}月\d{1,2}日)", verified_label)
    checked_label = date_match.group(1) if date_match else None
    deadline_text = next((line for line in lines if re.search(r"结束|截止|到期", line)), "")
    region = "国内/海外" if "国内" in text and "海外" in text else ("国内" if "国内" in text else ("海外" if "海外" in text else "待核实"))
    api = bool(re.search(r"能接\s*API|API\s*可用|API 调用", text, re.I))
    return {
        "name": title or "未命名 AI 福利",
        "kind": kind,
        "quota": quota,
        "description": description,
        "models": models_line.replace("能用：", "").replace("能用:", ""),
        "claim_url": claim_url or official_url,
        "official_url": official_url,
        "reference_verified_at": checked_label,
        "verification_label": verified_label,
        "deadline_text": deadline_text,
        "region": region,
        "api": api,
    }

def normalized_key(value):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", clean_text(value).lower())

def merge_mozhenzhen_references(items, references):
    by_key = {}
    for item in items:
        for key in (item.get("name"), item.get("vendor")):
            k = normalized_key(key)
            if k:
                by_key.setdefault(k, item)
    added = 0
    matched = 0
    for ref in references:
        candidates = [normalized_key(ref.get("name"))]
        match = None
        for key in candidates:
            if key and key in by_key:
                match = by_key[key]
                break
        if match is None:
            # Fall back to conservative containment against existing name/vendor; avoid fuzzy guessing.
            rkey = candidates[0]
            if rkey and len(rkey) >= 3:
                for item in items:
                    ikeys = [normalized_key(item.get("name")), normalized_key(item.get("vendor"))]
                    if any(rkey == k or (len(k) >= 3 and (rkey in k or k in rkey)) for k in ikeys if k):
                        match = item
                        break
        if match is not None:
            matched += 1
            match["reference_source_url"] = MOZHENZHEN_URL
            match["reference_official_url"] = ref.get("official_url")
            match["reference_claim_url"] = ref.get("claim_url")
            match["reference_verified_at"] = ref.get("reference_verified_at")
            match["reference_verification_label"] = ref.get("verification_label")
            match["reference_deadline_text"] = ref.get("deadline_text") or None
            match["reference_quota"] = ref.get("quota") or None
            if ref.get("official_url") and not match.get("source_url"):
                match["source_url"] = ref["official_url"]
            if ref.get("claim_url") and not match.get("claim_url"):
                match["claim_url"] = ref["claim_url"]
            match["reference_status"] = "external_reference_only"
            # The reference site's checked label is never promoted into our own verified_at/status.
        else:
            ref_hash = hashlib.sha1(normalized_key(ref.get("name")).encode("utf-8")).hexdigest()[:10]
            new_item = {
                "id": "mozhenzhen-" + ref_hash,
                "name": ref.get("name") or "未命名 AI 福利",
                "vendor": ref.get("name") or "待确认",
                "icon": (ref.get("name") or "A")[:1],
                "kind": ref.get("kind") or "限时羊毛",
                "quota": ref.get("quota") or "额度待本站核实",
                "unit": "",
                "models_count": len([x for x in (ref.get("models") or "").split("、") if x]),
                "models": ref.get("models") or "以官方页面为准",
                "description": ref.get("description") or "该条目来自模真真公开 AI 福利参考列表，本站尚未独立核实。",
                "region": ref.get("region") or "待核实",
                "api": bool(ref.get("api")),
                "card_required": None,
                "requirement": "参考站公开信息；绑卡与地区条件需本站复核",
                "url": ref.get("claim_url") or ref.get("official_url") or MOZHENZHEN_URL,
                "claim_url": ref.get("claim_url") or ref.get("official_url") or MOZHENZHEN_URL,
                "source_url": ref.get("official_url") or MOZHENZHEN_URL,
                "reference_source_url": MOZHENZHEN_URL,
                "reference_official_url": ref.get("official_url"),
                "reference_verified_at": ref.get("reference_verified_at"),
                "reference_verification_label": ref.get("verification_label"),
                "reference_deadline_text": ref.get("deadline_text") or None,
                "reference_quota": ref.get("quota") or None,
                "reference_status": "external_reference_only",
                "status": "待核实",
                "deadline_bj": None,
                "snapshot_status": "not_checked",
                "verification_note": "模真真公开页面收录线索；第三方的核实标签不等于本站核实，须查看官方页面证据。",
            }
            items.append(new_item)
            for k in (new_item.get("name"), new_item.get("vendor")):
                nk = normalized_key(k)
                if nk:
                    by_key[nk] = new_item
            added += 1
    print(f"[MOZHENZHEN] Matched {matched}, added {added} new reference leads")
    return items

def main():
    try:
        items = json.loads(RESOURCE_FILE.read_text(encoding="utf-8"))
    except Exception:
        items = []
    references = parse_mozhenzhen_page()
    if references:
        items = merge_mozhenzhen_references(items, references)
        RESOURCE_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    existing = json.loads(GAME_FILE.read_text(encoding="utf-8")) if GAME_FILE.exists() else []
    # Keep manually curated non-Steam offers; replace only our generated Steam records.
    offers = [x for x in existing if not str(x.get("id", "")).startswith("steam-")]
    try:
        discounts = steam_discount_rows()
        if not discounts:
            discounts = steamdb_discount_fallback()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            enriched = list(pool.map(enrich_discount, discounts))
        offers.extend(enriched)
    except Exception as exc:
        print("[WARN] Steam discounts collection failed:", str(exc)[:240])
    try:
        package_ids = steamdb_free_package_ids()
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            package_results = list(pool.map(parse_package, package_ids))
        for group in package_results:
            offers.extend(group)
    except Exception as exc:
        print("[WARN] Steam free promotions collection failed:", str(exc)[:240])
    # Stable deduplication by generated ID.
    deduped = {}
    for item in offers:
        deduped[item["id"]] = item
    GAME_FILE.write_text(json.dumps(list(deduped.values()), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    active_steam_free = sum(1 for x in deduped.values() if str(x.get("id", "")).startswith("steam-free-") and x.get("status") == "active")
    active_steam_discounts = sum(1 for x in deduped.values() if str(x.get("id", "")).startswith("steam-discount-") and x.get("status") == "active")
    print(f"[DONE] Wrote {len(deduped)} offers; Steam free active={active_steam_free}; Steam discounts active={active_steam_discounts}; Mozhenzhen references={len(references)}")

if __name__ == "__main__":
    main()
