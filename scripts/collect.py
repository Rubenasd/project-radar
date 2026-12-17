import json, os, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
DATA.mkdir(exist_ok=True)
NOW=datetime.now(timezone.utc)
HEADERS={"Accept":"application/vnd.github+json","User-Agent":"Project-Radar/2.0"}
TOKEN=os.getenv("GITHUB_TOKEN")
AUTH={"Authorization":"Bearer "+TOKEN} if TOKEN else {}
def get_json(url, headers=None):
    req=urllib.request.Request(url,headers={**HEADERS,**(headers or {})})
    with urllib.request.urlopen(req,timeout=25) as r: return json.loads(r.read().decode("utf-8"))
def gh_search(q):
    url="https://api.github.com/search/repositories?"+urllib.parse.urlencode({"q":q,"sort":"updated","order":"desc","per_page":100})
    return get_json(url,AUTH).get("items",[])
SEED_DIRECTORIES=[
    ("HelloGitHub","521xueweihan/HelloGitHub"),
    ("awesome-selfhosted","awesome-selfhosted/awesome-selfhosted"),
    ("awesome-curated","JuanTorchia/awesome-curated"),
    ("awesome-tools","kritagyadubey/awesome-tools"),
    ("trending-open-sources","tawanorg/trending-open-sources"),
    ("awesome-free-tools","leoraclet/awesome-free-tools"),
]
def directory_candidates():
    """Read curated directory READMEs, extract GitHub project links, then resolve real repos."""
    links={}
    for label,slug in SEED_DIRECTORIES:
        try:
            req=urllib.request.Request("https://api.github.com/repos/"+slug+"/readme",
                headers={**HEADERS,**AUTH,"Accept":"application/vnd.github.raw"})
            with urllib.request.urlopen(req,timeout=25) as response:
                readme=response.read().decode("utf-8","replace")
            for owner,name in __import__("re").findall(r"https?://github\\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",readme):
                full=owner+"/"+name.rstrip(".,);]}")
                low=full.lower()
                if owner.lower() in {"sponsors","topics","collections","settings","orgs","marketplace"}: continue
                if any(x in low for x in ("/issues","/pull","/discussions","/blob/","/tree/","/wiki","/releases","/commit")): continue
                if full.lower()==slug.lower(): continue
                links.setdefault(full,set()).add(label)
        except Exception as e: print("Directory read failed:",slug,e)
    resolved=[]
    ordered=sorted(links.items(),key=lambda item:(-len(item[1]),item[0].lower()))[:100]
    for full,labels in ordered:
        try:
            r=get_json("https://api.github.com/repos/"+full,AUTH)
            if r.get("fork") or r.get("archived"): continue
            r["_lanes"]=["directory"]
            r["_directory_sources"]=sorted(labels)
            resolved.append(r)
        except Exception: pass
        time.sleep(.08)
    print("Resolved",len(resolved),"projects from curated directories")
    return resolved
def category(repo):
    text=" ".join([repo.get("name",""),repo.get("description") or ""]+repo.get("topics",[])).lower()
    if any(x in text for x in ["ai","llm","gpt","machine-learning","agent","模型","人工智能"]): return "AI"
    if any(x in text for x in ["productivity","notes","todo","workflow","automation","效率","笔记"]): return "productivity"
    if any(x in text for x in ["developer","devtool","cli","ide","editor","terminal","api","sdk"]): return "developer"
    return "other"
def hn_search(name,full_name):
    try:
        query=urllib.parse.quote(full_name)
        hits=get_json("https://hn.algolia.com/api/v1/search?query="+query+"&tags=story").get("hits",[])
        if not hits and name: hits=get_json("https://hn.algolia.com/api/v1/search?query="+urllib.parse.quote(name)+"&tags=story").get("hits",[])
        return sum(int(x.get("points") or 0) for x in hits[:10]),len(hits),[{"title":x.get("title"),"url":x.get("url") or ("https://news.ycombinator.com/item?id="+str(x.get("objectID"))),"points":x.get("points",0)} for x in hits[:5]]
    except Exception: return 0,0,[]
def main():
    recent=(NOW-timedelta(days=30)).date().isoformat()
    # Broad discovery plus a deliberately low-star, recently maintained "hidden gem" lane.
    queries=[
      ("fresh",f"created:>{(NOW-timedelta(days=60)).date().isoformat()} stars:>=20 fork:false"),
      ("active",f"pushed:>{(NOW-timedelta(days=14)).date().isoformat()} stars:>=100 fork:false"),
      ("hidden",f"pushed:>{recent} stars:20..3000 fork:false"),
      ("hidden",f"created:>{(NOW-timedelta(days=180)).date().isoformat()} pushed:>{recent} stars:30..1500 fork:false topic:tool"),
      ("ai",f"pushed:>{recent} stars:20..3000 fork:false (topic:ai OR topic:llm OR topic:machine-learning)"),
      ("free",f"pushed:>{recent} stars:10..5000 fork:false (topic:opensource OR topic:free OR topic:privacy)"),
      ("selfhosted",f"pushed:>{recent} stars:20..5000 fork:false topic:self-hosted"),
      ("everyday",f"pushed:>{recent} stars:20..5000 fork:false (topic:productivity OR topic:notes OR topic:automation OR topic:utility)")
    ]
    found={}
    for lane,q in queries:
        try:
            for r in gh_search(q):
                key=r.get("full_name")
                if key:
                    if key not in found: r["_lanes"]=[]
                    found.setdefault(key,r)
                    if lane not in found[key]["_lanes"]: found[key]["_lanes"].append(lane)
        except Exception as e: print("GitHub query failed:",q,e)
        time.sleep(.2)
    for r in directory_candidates():
        key=r.get("full_name")
        if key:
            if key not in found: r["_lanes"]=r.get("_lanes",[])
            found.setdefault(key,r)
            found[key]["_directory_sources"]=r.get("_directory_sources",found[key].get("_directory_sources",[]))
            if "directory" not in found[key]["_lanes"]: found[key]["_lanes"].append("directory")
    old={}
    history_path=DATA/"snapshots.json"
    if history_path.exists():
        try: old=json.loads(history_path.read_text(encoding="utf-8"))
        except Exception: old={}
    snapshots=old.get("snapshots",[])
    current={}
    projects=[]
    # Keep a useful blend: smaller projects first in the hidden-gem lane, then broader candidates.
    candidates=sorted(found.values(),key=lambda r:(
      0 if "hidden" in r.get("_lanes",[]) else 1,
      int(r.get("stargazers_count",0)),
      r.get("pushed_at") or ""
    ),reverse=False)[:160]
    for r in candidates[:120]:
        full=r["full_name"]; stars=int(r.get("stargazers_count",0)); current[full]=stars
        prev24=None; prev7=None
        for snap in reversed(snapshots):
            try: age=(NOW-datetime.fromisoformat(snap["at"])).total_seconds()/3600
            except Exception: continue
            if full in snap.get("stars",{}):
                if prev24 is None and age>=20: prev24=stars-int(snap["stars"][full])
                if prev7 is None and age>=144: prev7=stars-int(snap["stars"][full])
                if prev24 is not None and prev7 is not None: break
        hn_points,hn_count,hn_stories=hn_search(r.get("name",""),full)
        lanes=r.get("_lanes",[])
        hidden=stars<=3000 and (("hidden" in lanes) or stars<=1200)
        p={"full_name":full,"name":r.get("name"),"description":r.get("description") or "","url":r.get("html_url"),"stars":stars,"growth24h":prev24,"growth7d":prev7,"updated_at":r.get("pushed_at") or r.get("updated_at"),"language":r.get("language"),"topics":r.get("topics",[]),"category":category(r),"hn_points":hn_points,"hn_count":hn_count,"hn_stories":hn_stories,"license":(r.get("license") or {}).get("spdx_id"),"source":"精选目录 + GitHub Search" if "directory" in lanes else "GitHub Search","directory_sources":r.get("_directory_sources",[]),"homepage":r.get("homepage") or "","discovery_lanes":lanes,"is_hidden_gem":hidden,"video_angle":"用一个具体任务演示它如何节省时间、降低成本或替代复杂操作。","verification_note":"发布前需亲自安装/试用，核对官网、价格、系统要求与中文平台内容。"}
        projects.append(p)
        time.sleep(.06)
    snapshots.append({"at":NOW.isoformat(),"stars":current})
    snapshots=snapshots[-10:]
    history_path.write_text(json.dumps({"snapshots":snapshots},ensure_ascii=False,indent=2),encoding="utf-8")
    projects.sort(key=lambda p:(p["is_hidden_gem"],p["hn_points"]>0,p["stars"]),reverse=True)
    meta={"generated_at":NOW.isoformat(),"project_count":len(projects),"hidden_gem_count":sum(p["is_hidden_gem"] for p in projects),"sources":["GitHub Search API","Hacker News Algolia API","精选目录 README 链接解析"],"seed_directories":[{"name":name,"url":"https://github.com/"+slug} for name,slug in SEED_DIRECTORIES],"projects":projects}
    (DATA/"projects.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Collected",len(projects),"projects;",meta["hidden_gem_count"],"hidden-gem candidates at",NOW.isoformat())
if __name__=="__main__": main()
