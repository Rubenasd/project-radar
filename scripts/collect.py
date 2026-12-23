import json, os, re, time, urllib.parse, urllib.request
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
            for owner,name in __import__("re").findall(r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",readme):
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
# High-confidence abuse / SEO patterns. These are exclusion rules, not quality rankings.
BLOCK_TERMS = (
    "crack", "cracked", "keygen", "key generator", "serial key", "kms activator",
    "software activator", "pirated", "warez", "aimbot", "wallhack", "game cheat",
    "game cheats", "cheat engine", "mod menu", "game hack", "frp bypass",
    "samsung mtp", "mtp tool", "camtasia 2025", "外挂", "破解", "免激活", "激活工具", "破解器", "注册码", "序列号", "盗版", "注入器", "游戏修改器"
)
SEO_PHRASES = (
    "download full version", "free full version", "crack download",
    "serial number", "license key", "activation key", "100% working",
    "latest version download", "official download"
)
BRAND_BAIT = ("camtasia", "photoshop", "samsung", "office", "windows", "winrar", "autocad")

def repo_quality(repo):
    """Return (eligible, score, flags); never treat discovery as software verification."""
    name = (repo.get("name") or "").lower()
    desc = (repo.get("description") or "").lower()
    topics = " ".join(repo.get("topics") or []).lower()
    text = " ".join((name, desc, topics))
    flags = []
    if any(term in text for term in BLOCK_TERMS):
        return False, 0, ["blocked_term"]
    if any(term in desc for term in SEO_PHRASES):
        return False, 0, ["seo_download_phrase"]
    if re.search(r"\b20(?:2[0-9]|3[0-5])\b", name) and any(brand in name for brand in BRAND_BAIT):
        return False, 0, ["brand_year_bait"]
    # Repeated keyword stuffing is a strong SEO-farm signal.
    words = re.findall(r"[a-z0-9]{3,}", desc)
    if len(words) >= 12 and len(set(words)) / max(len(words), 1) < 0.48:
        return False, 0, ["keyword_stuffing"]
    score = 0
    stars = int(repo.get("stargazers_count") or 0)
    forks = int(repo.get("forks_count") or 0)
    size = int(repo.get("size") or 0)
    if repo.get("description"): score += 10
    if repo.get("topics"): score += min(15, len(repo.get("topics") or []) * 3)
    if repo.get("homepage"): score += 8
    if repo.get("license"): score += 8
    if repo.get("has_issues"): score += 5
    if repo.get("has_wiki"): score += 2
    if stars >= 10: score += 8
    if stars >= 100: score += 8
    if forks >= 5: score += 8
    if size >= 100: score += 8
    pushed = repo.get("pushed_at")
    if pushed:
        try:
            age = (NOW - datetime.fromisoformat(pushed.replace("Z", "+00:00"))).days
            score += 15 if age <= 90 else 8 if age <= 365 else 0
        except Exception:
            flags.append("invalid_push_date")
    if not repo.get("description"): flags.append("missing_description")
    if not repo.get("homepage"): flags.append("no_homepage")
    if not repo.get("license"): flags.append("no_license")
    if stars < 3 and forks == 0: flags.append("very_low_community_signal")
    if size < 20: flags.append("tiny_repository")
    return True, min(score, 100), flags

def star_growth_history(full_name):
    """Use GitHub's privacy-safe aggregated star history; no individual stargazer data."""
    try:
        payload=get_json("https://api.github.com/repos/"+full_name+"/stargazers/history?per_page=30",AUTH)
        daily={}
        for week in payload:
            start=datetime.fromtimestamp(int(week.get("week",0)),timezone.utc).date()
            for offset,count in enumerate(week.get("days",[])):
                daily[start+timedelta(days=offset)]=int(count or 0)
        today=NOW.date()
        g1=sum(v for d,v in daily.items() if d>=today-timedelta(days=1) and d<=today)
        g7=sum(v for d,v in daily.items() if d>today-timedelta(days=7) and d<=today)
        g30=sum(v for d,v in daily.items() if d>today-timedelta(days=30) and d<=today)
        return {"growth1d":g1,"growth7d":g7,"growth30d":g30,"growth_source":"GitHub daily star history"}
    except Exception as e:
        print("Star history unavailable:",full_name,e)
        return {"growth1d":None,"growth7d":None,"growth30d":None,"growth_source":"unavailable"}

def external_candidates():
    """Discover non-GitHub products and websites from public Hacker News stories."""
    searches=["Show HN tool","free software alternative","AI tool","Chrome extension","productivity app","useful website","open source alternative","automation tool"]
    blocked=("youtube.com","youtu.be","twitter.com","x.com","reddit.com","linkedin.com","facebook.com","instagram.com","tiktok.com","news.ycombinator.com","github.com")
    found={}
    for term in searches:
        try:
            url="https://hn.algolia.com/api/v1/search?"+urllib.parse.urlencode({"query":term,"tags":"story","hitsPerPage":30,"numericFilters":"points>=2"})
            for hit in get_json(url).get("hits",[]):
                link=hit.get("url") or ""; title=(hit.get("title") or "").strip()
                if not link or not title: continue
                parsed=urllib.parse.urlparse(link); host=(parsed.netloc or "").lower().removeprefix("www.")
                if parsed.scheme not in ("http","https") or not host or any(host==d or host.endswith("."+d) for d in blocked): continue
                key=link.split("#",1)[0].rstrip("/")
                if key not in found:
                    points=int(hit.get("points") or 0)
                    found[key]={"full_name":"web:"+host+parsed.path[:80],"name":title[:140],"description":(hit.get("story_text") or "").strip()[:500],"url":link,"homepage":link,"stars":0,"growth24h":None,"growth7d":None,"growth1d":None,"growth30d":None,"growth_source":"not_applicable","star_growth_rate7d":None,"updated_at":hit.get("created_at"),"language":None,"topics":[],"category":category({"name":title,"description":(hit.get("story_text") or ""),"topics":[]}),"hn_points":points,"hn_count":1,"hn_stories":[{"title":title,"url":link,"points":points}],"license":None,"source":"Hacker News 外部产品/网站发现","directory_sources":[],"discovery_lanes":["external_web"],"is_hidden_gem":False,"is_rising_star":False,"quality_score":None,"quality_flags":["external_site_not_verified"],"review_status":"needs_human_verification","safe_to_download":False,"video_angle":"打开网站或产品，验证一个普通用户能完成的具体任务。","verification_note":"外部网站候选，需核验真实性、价格、隐私政策、可用性及短视频平台重复度。"}
                else:
                    found[key]["hn_points"]+=int(hit.get("points") or 0); found[key]["hn_count"]+=1
        except Exception as e: print("External discovery failed:",term,e)
        time.sleep(.15)
    results=sorted(found.values(),key=lambda x:(x["hn_points"],x["hn_count"]),reverse=True)[:40]
    print("Discovered",len(results),"non-GitHub website/product candidates")
    return results

def category(repo):
    """Classify discoveries into the six Resource Daily editorial lanes."""
    text=" ".join([repo.get("name",""),repo.get("description") or ""]+repo.get("topics",[])).lower()
    groups=[
      ("AI",["agent skill","agent-skills","claude skill","mcp","llm","gpt","ai ","ai-","artificial intelligence","machine-learning","machine learning","prompt","人工智能","大模型","智能体","技能包"]),
      ("network",["cloud drive","cloud storage","nas","alist","openlist","aria2","motrix","download manager","downloader","file transfer","localsend","网盘","下载加速","下载器","文件传输","网络加速","同步盘"]),
      ("fun",["game","小游戏","funny","joke","prank","meme","toy","摸鱼","解压","interactive game","online game","neal.fun"]),
      ("magic",["wallpaper","desktop customization","desktop pet","virtual pet","screensaver","screen effect","visualizer","live wallpaper","奇特","创意软件","桌面美化","动态壁纸","屏幕特效"]),
      ("productivity",["productivity","workflow","automation","clipboard","launcher","window manager","keyboard shortcut","batch rename","效率","自动化","快捷启动","剪贴板","批量重命名"]),
      ("practical",["utility","converter","compress","ocr","pdf","backup","cleaner","optimizer","file search","password manager","privacy","工具","转换","压缩","识别","备份","清理","搜索","隐私"])
    ]
    for lane,terms in groups:
        if any(term in text for term in terms): return lane
    return "magic"
def hn_search(name,full_name):
    try:
        query=urllib.parse.quote(full_name)
        hits=get_json("https://hn.algolia.com/api/v1/search?query="+query+"&tags=story").get("hits",[])
        if not hits and name: hits=get_json("https://hn.algolia.com/api/v1/search?query="+urllib.parse.quote(name)+"&tags=story").get("hits",[])
        return sum(int(x.get("points") or 0) for x in hits[:10]),len(hits),[{"title":x.get("title"),"url":x.get("url") or ("https://news.ycombinator.com/item?id="+str(x.get("objectID"))),"points":x.get("points",0)} for x in hits[:5]]
    except Exception: return 0,0,[]
def deduplicate_daily(projects):
    """Suppress exact discoveries already shown in the previous 30 days."""
    seen_path=DATA/"seen-items.json"
    try: history=json.loads(seen_path.read_text(encoding="utf-8"))
    except Exception: history={}
    # Seed the guard from earlier daily archives when enabling dedup for the first time.
    if not history:
        for archived in (DATA/"archive").glob("????-??-??.json"):
            try:
                archived_date=datetime.strptime(archived.stem,"%Y-%m-%d").replace(tzinfo=timezone.utc)
                archived_data=json.loads(archived.read_text(encoding="utf-8"))
                for old_item in archived_data.get("projects",[]):
                    old_full=(old_item.get("full_name") or "").strip().lower()
                    old_url=(old_item.get("url") or old_item.get("homepage") or "").strip()
                    if old_full.startswith("web:"):
                        old_parsed=urllib.parse.urlsplit(old_url)
                        old_key="web:"+(old_parsed.netloc or "").lower().removeprefix("www.")+old_parsed.path.rstrip("/")
                    else: old_key="repo:"+old_full if old_full else "url:"+old_url.lower().split("#",1)[0].rstrip("/")
                    if old_key: history[old_key]={"name":old_item.get("name") or old_full,"url":old_url,"first_seen":archived_date.isoformat(),"last_seen":archived_date.isoformat(),"appearances":1}
            except Exception as e: print("Archive dedup seed skipped:",archived,e)
    cutoff=NOW-timedelta(days=30)
    beijing_date=(NOW+timedelta(hours=8)).date()
    active={}
    for key,value in history.items():
        try:
            last=datetime.fromisoformat(value.get("last_seen","").replace("Z","+00:00"))
            if last.tzinfo is None: last=last.replace(tzinfo=timezone.utc)
            if last>=cutoff: active[key]=value
        except Exception: continue
    unique=[]; batch=set(); repeated=0
    for p in projects:
        full=(p.get("full_name") or "").strip().lower()
        url=(p.get("url") or p.get("homepage") or "").strip()
        if full.startswith("web:"):
            parsed=urllib.parse.urlsplit(url)
            host=(parsed.netloc or "").lower().removeprefix("www.")
            path=parsed.path.rstrip("/")
            key="web:"+host+path
        else:
            key="repo:"+full if full else "url:"+url.lower().split("#",1)[0].rstrip("/")
        if not key or key in batch:
            repeated+=1
            continue
        batch.add(key)
        if key in active:
            last=datetime.fromisoformat(active[key]["last_seen"].replace("Z","+00:00"))
            if last.tzinfo is None: last=last.replace(tzinfo=timezone.utc)
            active[key]["last_seen"]=NOW.isoformat()
            active[key]["appearances"]=int(active[key].get("appearances",1))+1
            # Keep same-day reruns stable; suppress only discoveries from earlier days.
            if (last+timedelta(hours=8)).date()==beijing_date:
                unique.append(p)
            else: repeated+=1
            continue
        active[key]={"name":p.get("name") or full,"url":url,"first_seen":NOW.isoformat(),"last_seen":NOW.isoformat(),"appearances":1}
        unique.append(p)
    seen_path.write_text(json.dumps(active,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Duplicate guard:",len(unique),"new;",repeated,"repeated/duplicate candidates suppressed")
    return unique

def main():
    recent=(NOW-timedelta(days=30)).date().isoformat()
    # Broad discovery plus a deliberately low-star, recently maintained "hidden gem" lane.
    queries=[
      ("fresh",f"created:>{(NOW-timedelta(days=60)).date().isoformat()} stars:>=20 fork:false"),
      ("active",f"pushed:>{(NOW-timedelta(days=14)).date().isoformat()} stars:>=100 fork:false"),
      ("rising",f"pushed:>{recent} stars:>=500 fork:false"),
      ("hidden",f"pushed:>{recent} stars:20..3000 fork:false"),
      ("hidden",f"created:>{(NOW-timedelta(days=180)).date().isoformat()} pushed:>{recent} stars:30..1500 fork:false topic:tool"),
      ("ai",f"pushed:>{recent} stars:20..3000 fork:false (topic:ai OR topic:llm OR topic:machine-learning)"),
      ("free",f"pushed:>{recent} stars:10..5000 fork:false (topic:opensource OR topic:free OR topic:privacy)"),
      ("selfhosted",f"pushed:>{recent} stars:20..5000 fork:false topic:self-hosted"),
      ("everyday",f"pushed:>{recent} stars:20..5000 fork:false (topic:productivity OR topic:notes OR topic:automation OR topic:utility)"),
      # Focused queries populate the five isolated GitHub discovery shelves.
      ("prompts",f"pushed:>{recent} stars:>=5 fork:false (topic:prompt OR topic:prompts OR topic:prompt-engineering)"),
      ("prompts",f"pushed:>{recent} stars:>=5 fork:false prompt in:name,description,readme"),
      ("skills",f"pushed:>{recent} stars:>=5 fork:false (topic:agent-skills OR topic:claude-skills OR topic:skills)"),
      ("skills",f"pushed:>{recent} stars:>=5 fork:false skill in:name,description,readme"),
      ("mcp",f"pushed:>{recent} stars:>=5 fork:false (topic:mcp OR topic:model-context-protocol)"),
      ("software",f"pushed:>{recent} stars:>=10 fork:false (topic:desktop-app OR topic:web-app OR topic:mobile-app OR topic:browser-extension OR topic:electron OR topic:tauri)"),
      ("tools",f"pushed:>{recent} stars:>=10 fork:false (topic:cli OR topic:developer-tools OR topic:utilities OR topic:automation OR topic:network-tools)")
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
    eligible=[]
    rejected=0
    for repo in found.values():
        ok, quality, flags = repo_quality(repo)
        if not ok:
            rejected += 1
            continue
        repo["_quality_score"] = quality
        repo["_quality_flags"] = flags
        eligible.append(repo)
    print("Quality gate:",len(eligible),"eligible;",rejected,"rejected as spam / abuse")
    candidates=sorted(eligible,key=lambda r:(
      -int(r.get("_quality_score",0)),
      0 if "hidden" in r.get("_lanes",[]) else 1,
      -int(r.get("stargazers_count",0)),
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
        star_history=star_growth_history(full)
        lanes=r.get("_lanes",[])
        hidden=stars<=3000 and (("hidden" in lanes) or stars<=1200)
        p={"full_name":full,"name":r.get("name"),"description":r.get("description") or "","url":r.get("html_url"),"stars":stars,"growth24h":prev24,"growth7d":star_history.get("growth7d") if star_history.get("growth7d") is not None else prev7,"growth1d":star_history.get("growth1d"),"growth30d":star_history.get("growth30d"),"growth_source":star_history.get("growth_source"),"star_growth_rate7d":round((star_history.get("growth7d") or 0)/max(stars-(star_history.get("growth7d") or 0),1)*100,2) if star_history.get("growth7d") is not None else None,"updated_at":r.get("pushed_at") or r.get("updated_at"),"language":r.get("language"),"topics":r.get("topics",[]),"category":category(r),"hn_points":hn_points,"hn_count":hn_count,"hn_stories":hn_stories,"license":(r.get("license") or {}).get("spdx_id"),"source":"精选目录 + GitHub Search" if "directory" in lanes else "GitHub Search","directory_sources":r.get("_directory_sources",[]),"homepage":r.get("homepage") or "","discovery_lanes":lanes,"is_hidden_gem":hidden,"is_rising_star":bool(star_history.get("growth7d") is not None and star_history.get("growth7d",0)>=15 and (star_history.get("growth7d",0)/max(stars-star_history.get("growth7d",0),1))>=0.02),"quality_score":r.get("_quality_score",0),"quality_flags":r.get("_quality_flags",[]),"review_status":"needs_human_verification","safe_to_download":False,"video_angle":"用一个具体任务演示它如何节省时间、降低成本或替代复杂操作。","verification_note":"发布前需亲自安装/试用，核对官网、价格、系统要求与中文平台内容。"}
        projects.append(p)
        time.sleep(.06)
    snapshots.append({"at":NOW.isoformat(),"stars":current})
    snapshots=snapshots[-40:]
    history_path.write_text(json.dumps({"snapshots":snapshots},ensure_ascii=False,indent=2),encoding="utf-8")
    projects.extend(external_candidates())
    projects=deduplicate_daily(projects)
    projects.sort(key=lambda p:(p.get("source","").startswith("Hacker News 外部"),p.get("category") in ("magic","fun"),p.get("is_hidden_gem"),p.get("hn_points",0),p.get("stars",0)),reverse=True)
    meta={"generated_at":NOW.isoformat(),"project_count":len(projects),"github_project_count":sum(1 for p in projects if not p.get("full_name","").startswith("web:")),"duplicate_guard":"30-day cooldown by canonical repository/site URL","external_candidate_count":sum(1 for p in projects if p.get("full_name","").startswith("web:")),"hidden_gem_count":sum(p["is_hidden_gem"] for p in projects),"sources":["GitHub Search API","Hacker News Algolia API（含外部网站/产品发现）","精选目录 README 链接解析"],"seed_directories":[{"name":name,"url":"https://github.com/"+slug} for name,slug in SEED_DIRECTORIES],"projects":projects}
    (DATA/"projects.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    # Keep one dated snapshot per Beijing calendar day for the daily archive calendar.
    archive_dir=DATA/"archive"
    archive_dir.mkdir(exist_ok=True)
    local_date=(NOW+timedelta(hours=8)).date().isoformat()
    archive_file=archive_dir/(local_date+".json")
    archive_file.write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    archive_index=archive_dir/"index.json"
    try: dates=json.loads(archive_index.read_text(encoding="utf-8")).get("dates",[])
    except Exception: dates=[]
    dates=sorted(set(dates+[local_date]))[-90:]
    archive_index.write_text(json.dumps({"updated_at":NOW.isoformat(),"dates":dates},ensure_ascii=False,indent=2),encoding="utf-8")
    print("Collected",len(projects),"projects;",meta["hidden_gem_count"],"hidden-gem candidates at",NOW.isoformat())
if __name__=="__main__": main()
