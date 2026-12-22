"""Check official URLs and capture dated public-page evidence; never infer a free quota from reachability."""
import concurrent.futures, datetime as dt, hashlib, json, re, time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"/"resources.json"
EVIDENCE=ROOT/"evidence"/"screenshots"
UTC=dt.timezone.utc
BJ=ZoneInfo("Asia/Shanghai")
UA="Mozilla/5.0 (compatible; AIWoolEvidenceBot/1.0; +https://github.com/Rubenasd/project-radar)"
def stamp():
 now=dt.datetime.now(UTC)
 return now.isoformat(timespec="seconds").replace("+00:00","Z"),now.astimezone(BJ).isoformat(timespec="seconds")
def check(item):
 url=item.get("source_url") or item.get("url")
 if not url or urlparse(url).scheme not in ("http","https"):
  return item
 try:
  req=Request(url,headers={"User-Agent":UA,"Accept":"text/html,application/xhtml+xml"})
  with urlopen(req,timeout=18) as r:
   status=getattr(r,"status",200); raw=r.read(1_500_000); final=r.geturl()
  text=raw.decode("utf-8","replace")
  clean=re.sub(r"\\s+"," ",re.sub(r"<[^>]+>"," ",text))
  excerpt=clean[:1200]
  sha=hashlib.sha256(raw).hexdigest()
  item["http_status"]=status
  item["snapshot_status"]="reachable_not_verified" if 200<=status<400 else "http_error"
  item["snapshot_sha256"]=sha
  item["checked_url"]=final
  item["evidence_excerpt"]=excerpt[:700]
 except Exception as e:
  item["http_status"]=None
  item["snapshot_status"]="unreachable"
  item["snapshot_error"]=str(e)[:240]
 return item
def screenshot_pages(items):
 try:
  from playwright.sync_api import sync_playwright
 except Exception:
  print("[WARN] Playwright unavailable; no screenshots captured")
  return
 EVIDENCE.mkdir(parents=True,exist_ok=True)
 with sync_playwright() as p:
  browser=p.chromium.launch()
  for n,item in enumerate(items,1):
   if item.get("snapshot_status")!="reachable_not_verified": continue
   url=item.get("checked_url") or item.get("source_url") or item.get("url")
   try:
    page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
    page.goto(url,wait_until="domcontentloaded",timeout=12000)
    page.wait_for_timeout(900)
    path=EVIDENCE/(re.sub(r"[^a-zA-Z0-9_-]+","-",item["id"])[:90]+".png")
    page.screenshot(path=str(path),full_page=False,animations="disabled")
    item["evidence_screenshot"]="evidence/screenshots/"+path.name
    page.close()
   except Exception as e:
    item["screenshot_error"]=str(e)[:180]
   if n%20==0: print("[SCREENSHOT]",n,"/",len(items))
  browser.close()
def main():
 items=json.loads(DATA.read_text(encoding="utf-8"))
 now_utc,now_bj=stamp()
 with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
  items=list(pool.map(check,items))
 screenshot_pages(items)
 for x in items:
  x["fetched_at_utc"]=now_utc
  x["fetched_at_bj"]=now_bj
  # Public-page availability is not proof of quota, price, eligibility or deadline.
  if x.get("status")!="已核实": x["status"]="待核实"
  x["deadline_bj"]=None
 DATA.write_text(json.dumps(items,ensure_ascii=False,indent=2)+"\\n",encoding="utf-8")
 counts={}
 for x in items: counts[x["snapshot_status"]]=counts.get(x["snapshot_status"],0)+1
 print("Checked",len(items),"entries; snapshot states:",counts)
 print("Verified free offers:",sum(x.get("status")=="已核实" for x in items))
if __name__=="__main__": main()
