"""采集公开官方 RSS 资讯作为审核线索；不会自动认定免费额度。"""
import json, re, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
OUT = Path(__file__).resolve().parents[1] / "data" / "discoveries.json"
FEEDS = [
 ("Google AI Developers","https://developers.googleblog.com/feeds/posts/default"),
 ("Cloudflare Blog","https://blog.cloudflare.com/rss/"),
 ("Hugging Face Blog","https://huggingface.co/blog/feed.xml"),
]
KEYWORDS = re.compile(r"free|trial|credit|token|quota|pricing|免费|额度|赠送|开发者", re.I)
def clean(s):
 return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",s or "")).strip()
def parse(name,url):
 req=urllib.request.Request(url,headers={"User-Agent":"AI-Wool-Lab/1.0"})
 with urllib.request.urlopen(req,timeout=20) as response: root=ET.fromstring(response.read())
 out=[]
 for item in root.findall(".//item"):
  title=clean(item.findtext("title")); link=clean(item.findtext("link")); desc=clean(item.findtext("description")); date=clean(item.findtext("pubDate"))
  if title and link and (KEYWORDS.search(title) or KEYWORDS.search(desc)):
   out.append({"title":title[:180],"url":link,"summary":desc[:300],"source":name,"date":date[:80],"review_required":True})
 ns={"a":"http://www.w3.org/2005/Atom"}
 for entry in root.findall(".//a:entry",ns):
  title=clean(entry.findtext("a:title",default="",namespaces=ns)); el=entry.find("a:link",ns); link=el.attrib.get("href","") if el is not None else ""
  desc=clean(entry.findtext("a:summary",default="",namespaces=ns)); date=clean(entry.findtext("a:updated",default="",namespaces=ns))
  if title and link and (KEYWORDS.search(title) or KEYWORDS.search(desc)):
   out.append({"title":title[:180],"url":link,"summary":desc[:300],"source":name,"date":date[:80],"review_required":True})
 return out
def main():
 found=[]
 for name,url in FEEDS:
  try: found.extend(parse(name,url)); print("[OK]",name)
  except Exception as exc: print("[WARN]",name,exc)
 unique={x["url"]:x for x in found}
 OUT.write_text(json.dumps(list(unique.values())[:60],ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print("Wrote",len(unique),"review leads")
if __name__=="__main__": main()
