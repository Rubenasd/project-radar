import json, os, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
DATA.mkdir(exist_ok=True)
NOW=datetime.now(timezone.utc)
HEADERS={"Accept":"application/vnd.github+json","User-Agent":"Project-Radar/1.0"}
def get_json(url, headers=None):
    req=urllib.request.Request(url,headers={**HEADERS,**(headers or {})})
    with urllib.request.urlopen(req,timeout=25) as r: return json.loads(r.read().decode("utf-8"))
def gh_search(q):
    url="https://api.github.com/search/repositories?"+urllib.parse.urlencode({"q":q,"sort":"updated","order":"desc","per_page":100})
    token=os.getenv("GITHUB_TOKEN")
    return get_json(url,{"Authorization":"Bearer "+token} if token else {}).get("items",[])
def category(repo):
    text=" ".join([repo.get("name",""),repo.get("description") or ""]+repo.get("topics",[])).lower()
    if any(x in text for x in ["ai","llm","gpt","machine-learning","agent","模型","人工智能"]): return "AI"
    if any(x in text for x in ["productivity","notes","todo","workflow","automation","效率","笔记"]): return "productivity"
    if any(x in text for x in ["developer","devtool","cli","ide","editor","terminal","api","sdk"]): return "developer"
    return "other"
def hn_search(name,full_name):
    query=urllib.parse.quote(full_name)
    try:
        obj=get_json("https://hn.algolia.com/api/v1/search?query="+query+"&tags=story")
        hits=obj.get("hits",[])
        if not hits and name: hits=get_json("https://hn.algolia.com/api/v1/search?query="+urllib.parse.quote(name)+"&tags=story").get("hits",[])
        return sum(int(x.get("points") or 0) for x in hits[:10]),len(hits),[{"title":x.get("title"),"url":x.get("url") or ("https://news.ycombinator.com/item?id="+str(x.get("objectID"))),"points":x.get("points",0)} for x in hits[:5]]
    except Exception: return 0,0,[]
def main():
    queries=["created:>"+(NOW-timedelta(days=45)).date().isoformat()+" stars:>=30","pushed:>"+(NOW-timedelta(days=14)).date().isoformat()+" stars:>=100"]
    found={}
    for q in queries:
        try:
            for r in gh_search(q): found[r["full_name"]]=r
        except Exception as e: print("GitHub query failed:",e)
    old={}
    history_path=DATA/"snapshots.json"
    if history_path.exists():
        try: old=json.loads(history_path.read_text(encoding="utf-8"))
        except Exception: old={}
    snapshots=old.get("snapshots",[])
    current={}
    projects=[]
    for r in sorted(found.values(),key=lambda x:x.get("stargazers_count",0),reverse=True)[:100]:
        full=r["full_name"]; stars=int(r.get("stargazers_count",0)); current[full]=stars
        prev24=None; prev7=None
        for snap in reversed(snapshots):
            age=(NOW-datetime.fromisoformat(snap["at"])).total_seconds()/3600
            if full in snap.get("stars",{}):
                if prev24 is None and age>=20: prev24=stars-int(snap["stars"][full])
                if prev7 is None and age>=144: prev7=stars-int(snap["stars"][full])
                if prev24 is not None and prev7 is not None: break
        hn_points,hn_count,hn_stories=hn_search(r.get("name",""),full)
        projects.append({"full_name":full,"name":r.get("name"),"description":r.get("description") or "","url":r.get("html_url"),"stars":stars,"growth24h":prev24,"growth7d":prev7,"updated_at":r.get("pushed_at") or r.get("updated_at"),"language":r.get("language"),"topics":r.get("topics",[]),"category":category(r),"hn_points":hn_points,"hn_count":hn_count,"hn_stories":hn_stories,"license":(r.get("license") or {}).get("spdx_id")}))
        time.sleep(0.08)
    snapshots.append({"at":NOW.isoformat(),"stars":current})
    snapshots=snapshots[-10:]
    history_path.write_text(json.dumps({"snapshots":snapshots},ensure_ascii=False,indent=2),encoding="utf-8")
    projects.sort(key=lambda p:(p["hn_points"]>0,p["stars"]),reverse=True)
    (DATA/"projects.json").write_text(json.dumps({"generated_at":NOW.isoformat(),"project_count":len(projects),"projects":projects},ensure_ascii=False,indent=2),encoding="utf-8")
    print("Collected",len(projects),"projects at",NOW.isoformat())
if __name__=="__main__": main()
