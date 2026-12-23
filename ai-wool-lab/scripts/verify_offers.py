"""Verify AI offer facts against official pages; a successful HTTP request is never proof.

Existing screenshots are migrated to availability_screenshot. Only a matching quota amount,
unit, free-tier wording, and provider identity can set status=已核实 and produce an
official_quota_evidence screenshot. Ambiguous and recurring offers keep unknown deadlines.
"""
import concurrent.futures
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "resources.json"
EVIDENCE = ROOT / "evidence" / "screenshots"
UTC = dt.timezone.utc
BJ = ZoneInfo("Asia/Shanghai")
UA = "Mozilla/5.0 (compatible; WelfareRadarEvidenceBot/2.0; +https://github.com/Rubenasd/project-radar)"
FREE_TERMS = re.compile(r"\bfree\b|free tier|free plan|complimentary|no cost|免费|免费档|免费版|免费额度|免费层|免费调用", re.I)

def stamp():
    now = dt.datetime.now(UTC)
    return now.isoformat(timespec="seconds").replace("+00:00", "Z"), now.astimezone(BJ).isoformat(timespec="seconds")

def evidence_url(item):
    for key in ("reference_official_url", "source_url", "claim_url", "url"):
        value = item.get(key)
        if value and urlparse(value).scheme in ("http", "https") and "mozhenzhen.com" not in urlparse(value).netloc:
            return value
    return None

def fetch_page(url):
    req = Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml"})
    with urlopen(req, timeout=24) as response:
        raw = response.read(2_500_000)
        status = getattr(response, "status", 200)
        final = response.geturl()
    soup = BeautifulSoup(raw, "html.parser")
    for node in soup(["script", "style", "noscript", "svg"]):
        node.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
    return raw, status, final, text

def quota_unit_hints(quota):
    q = (quota or "").lower()
    hints = []
    pairs = [
        (r"积分|魔粒|点数|points?", ["积分", "魔粒", "点数", "point", "credit"]),
        (r"词元|tokens?", ["token"]),
        (r"theos", ["theos"]),
        (r"请求|调用|次数|次|补全|neurons?", ["request", "call", "次", "请求", "调用", "补全", "neuron"]),
        (r"小时|hours?", ["hour", "小时"]),
        (r"美元|美金|usd|\$", ["usd", "dollar", "$", "美元", "美金"]),
        (r"图片|张", ["image", "张", "图片"]),
        (r"视频|个视频", ["video", "视频"]),
        (r"积分|点数", ["credit", "积分", "点数"]),
    ]
    for pattern, values in pairs:
        if re.search(pattern, q, re.I):
            hints.extend(values)
    return list(dict.fromkeys(hints))

def numeric_quota_evidence(item, text):
    quota = str(item.get("quota") or item.get("reference_quota") or "")
    numbers = re.findall(r"\d[\d,]*(?:\.\d+)?", quota)
    if not numbers:
        return None
    low = text.lower()
    for number in numbers:
        normalized = number.replace(",", "")
        try:
            if "." not in normalized:
                digits = re.escape(normalized)
                if len(normalized) > 3:
                    digits = re.escape(normalized[:-3]) + r",?" + re.escape(normalized[-3:])
                number_re = r"(?<![\d.])" + digits + r"(?![\d.])"
            else:
                whole, fraction = normalized.split(".", 1)
                fraction = fraction.rstrip("0") or "0"
                number_re = r"(?<![\d.])" + re.escape(whole) + r"\." + re.escape(fraction) + r"0*(?![\d.])"
        except Exception:
            continue
        match = re.search(number_re, low)
        if not match:
            continue
        left, right = max(0, match.start() - 220), min(len(low), match.end() + 220)
        context = low[left:right]
        hints = quota_unit_hints(quota)
        unit_match = any(h.lower() in context for h in hints) if hints else False
        # Free wording must be near the matching amount; a generic "Free" in site navigation is insufficient.
        free_match = bool(FREE_TERMS.search(context))
        if unit_match and free_match:
            excerpt = text[left:right]
            return {
                "number": normalized,
                "unit_match": True,
                "free_wording_match": True,
                "excerpt": excerpt[:900],
            }
    return None

def identity_matches(item, final_url, text):
    hay = (text + " " + final_url).lower()
    candidates = [item.get("name"), item.get("vendor")]
    for candidate in candidates:
        value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", str(candidate or "").lower())
        if len(value) >= 3:
            normalized_hay = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", hay)
            if value in normalized_hay:
                return True, str(candidate)
    return False, None

def parse_explicit_deadline(text, item):
    # Preserve any previously recorded value. Never infer a year or timezone.
    if item.get("deadline_bj"):
        return item.get("deadline_bj")
    if item.get("kind") not in ("限时羊毛", "新人送"):
        return None
    pattern = re.compile(
        r"(?:截止|结束|到期|expires?|ends?|valid until)[^0-9]{0,50}"
        r"(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?"
        r"(?:[ T,，]+(\d{1,2}):(\d{2}))?\s*"
        r"(UTC|GMT|Z|北京时间|中国标准时间|日本时间|JST|[+-]\d{2}:?\d{2})",
        re.I,
    )
    match = pattern.search(text)
    if not match:
        # Also accept a complete ISO timestamp with explicit Z/UTC offset.
        match = re.search(
            r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::\d{2})?"
            r"(Z|UTC|GMT|[+-]\d{2}:?\d{2})",
            text,
            re.I,
        )
        if not match:
            return None
        y, month, day, hour, minute, zone_text = match.groups()
    else:
        y, month, day, hour, minute, zone_text = match.groups()
    try:
        # A date without an explicit hour/minute is not an exact deadline.
        if hour is None or minute is None:
            return None
        hour = int(hour)
        minute = int(minute)
        zone = zone_text.upper()
        if zone in ("UTC", "GMT", "Z"):
            tz = UTC
        elif zone in ("北京时间", "中国标准时间"):
            tz = BJ
        elif zone in ("日本时间", "JST"):
            tz = ZoneInfo("Asia/Tokyo")
        else:
            offset_match = re.fullmatch(r"([+-])(\d{2}):?(\d{2})", zone_text)
            if not offset_match:
                return None
            sign = 1 if offset_match.group(1) == "+" else -1
            tz = dt.timezone(sign * dt.timedelta(hours=int(offset_match.group(2)), minutes=int(offset_match.group(3))))
        value = dt.datetime(int(y), int(month), int(day), hour, minute, tzinfo=tz)
        return value.astimezone(BJ).strftime("%Y-%m-%d %H:%M") + "（北京时间）"
    except (ValueError, TypeError):
        return None

def check(item):
    url = evidence_url(item)
    now_utc, now_bj = stamp()
    item["fetched_at_utc"] = now_utc
    item["fetched_at_bj"] = now_bj
    item["verification_source_url"] = url
    if not url:
        item["snapshot_status"] = "no_official_url"
        item["offer_verification_status"] = "not_verified"
        item["status"] = "待核实"
        item["verification_note"] = "没有可用于独立核实的官方页面；第三方参考链接不计为官方证据。"
        return item
    try:
        raw, status, final, text = fetch_page(url)
        item["http_status"] = status
        item["checked_url"] = final
        item["snapshot_sha256"] = hashlib.sha256(raw).hexdigest()
        item["snapshot_status"] = "reachable_not_verified" if 200 <= status < 400 else "http_error"
        item["availability_excerpt"] = text[:700]
        item["snapshot_checked_at"] = now_utc
        identity_ok, identity = identity_matches(item, final, text)
        quota_evidence = numeric_quota_evidence(item, text)
        if 200 <= status < 400 and identity_ok and quota_evidence:
            item["status"] = "已核实"
            item["offer_verification_status"] = "official_quota_evidence"
            item["verification_method"] = "official_identity_plus_quota_number_unit_and_free_wording"
            item["verified_at"] = now_bj[:10]
            item["verified_identity_match"] = identity
            item["verified_quota_number"] = quota_evidence["number"]
            item["verified_evidence_excerpt"] = quota_evidence["excerpt"]
            item["verification_note"] = "官方页面同时出现提供方标识、对应额度数字/单位及免费权益表述；仍需按页面查看地区、账号资格和限制。"
        else:
            item["status"] = "待核实"
            item["offer_verification_status"] = "not_verified"
            if item.get("evidence_screenshot_kind") == "official_quota_evidence" and item.get("evidence_screenshot"):
                item["historical_evidence_screenshot"] = item.pop("evidence_screenshot")
                item["historical_evidence_note"] = "该截图曾记录到官方额度证据，但本次核验未能复现；不再作为当前有效证据。"
                item["evidence_screenshot_kind"] = "historical_not_current"
            item.pop("verified_at", None)
            item.pop("verified_identity_match", None)
            item.pop("verified_quota_number", None)
            item.pop("verified_evidence_excerpt", None)
            reasons = []
            if not identity_ok:
                reasons.append("官方页面未找到明确提供方/产品标识")
            if not quota_evidence:
                reasons.append("未找到与记录额度匹配的数字、单位和免费权益表述")
            item["verification_note"] = "；".join(reasons) or "页面可访问，但不能证明额度本身。"
        deadline = parse_explicit_deadline(text, item)
        if deadline:
            item["deadline_bj"] = deadline
        # Preserve existing deadlines and reference text. Never clear deadline_bj globally.
        if item.get("reference_deadline_text") and not item.get("deadline_bj"):
            item["deadline_status"] = "参考站有截止描述，但未获得带年份的官方截止时间"
        elif item.get("kind") in ("每天领", "每月领") and not item.get("deadline_bj"):
            item["deadline_status"] = "周期性额度；活动截止时间不适用或官方未公布"
        elif item.get("kind") == "限时羊毛" and not item.get("deadline_bj"):
            item["deadline_status"] = "限时活动；官方精确截止时间尚未核实"
    except Exception as exc:
        item["http_status"] = None
        item["snapshot_status"] = "unreachable"
        item["snapshot_error"] = str(exc)[:240]
        item["offer_verification_status"] = "not_verified"
        item["status"] = "待核实"
        item["verification_note"] = "官方页面未能读取；不能将第三方描述或网页可访问状态视为额度核实。"
    return item

def screenshot_verified(items):
    verified = [x for x in items if x.get("offer_verification_status") == "official_quota_evidence"]
    if not verified:
        print("[SCREENSHOT] No official quota matches; existing availability screenshots are not promoted to proof.")
        return
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("[WARN] Playwright unavailable; official proof screenshots not captured")
        return
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for item in verified:
            url = item.get("verification_source_url") or item.get("checked_url")
            try:
                page = browser.new_page(viewport={"width": 1440, "height": 1100}, device_scale_factor=1)
                page.goto(url, wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(700)
                path = EVIDENCE / (re.sub(r"[^a-zA-Z0-9_-]+", "-", item["id"])[:80] + "-official-proof.png")
                page.screenshot(path=str(path), full_page=True, animations="disabled")
                item["evidence_screenshot"] = "evidence/screenshots/" + path.name
                item["evidence_screenshot_kind"] = "official_quota_evidence"
                item["evidence_screenshot_at"] = stamp()[1]
                page.close()
            except Exception as exc:
                item["evidence_screenshot_error"] = str(exc)[:200]
        browser.close()

def main():
    items = json.loads(DATA.read_text(encoding="utf-8"))
    # Previous screenshots prove only a page loaded. Keep them as availability snapshots.
    for item in items:
        old = item.get("evidence_screenshot")
        if old and item.get("evidence_screenshot_kind") != "official_quota_evidence":
            item["availability_screenshot"] = old
            item["availability_screenshot_kind"] = "page_reachable_only"
            item.pop("evidence_screenshot", None)
        # Historical checked dates from the prior import are reference metadata, not our verification.
        if item.get("verified_at") and item.get("status") != "已核实":
            item["reference_verified_at"] = item.get("verified_at")
            item.pop("verified_at", None)
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        items = list(pool.map(check, items))
    screenshot_verified(items)
    DATA.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts = {}
    for item in items:
        key = item.get("offer_verification_status", "not_verified")
        counts[key] = counts.get(key, 0) + 1
    print(f"Checked {len(items)} AI items; verification states={counts}; explicit deadlines={sum(bool(x.get('deadline_bj')) for x in items)}")
    print("Important: a reachable page or screenshot alone never sets status=已核实.")

if __name__ == "__main__":
    main()
