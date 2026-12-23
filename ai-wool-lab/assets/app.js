const $=s=>document.querySelector(s);
const STORAGE="welfare-radar-ai-v4";
let all=[],projects=[],projectMeta={},gameOffers=[],softwareOffers=[],section="ai",sub="all",kind="全部",vendor="全部",scope="全部",apiOnly=false,search="",view="list",sort="stars";
let state=loadState();
const esc=s=>String(s??"").replace(/[&<>\"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function loadState(){try{return JSON.parse(localStorage.getItem(STORAGE))||{claimed:{},hidden:[]}}catch{return {claimed:{},hidden:[]}}}
function save(){try{localStorage.setItem(STORAGE,JSON.stringify(state))}catch(e){}}
const day=()=>new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
const month=()=>day().slice(0,7);
function claimRecord(id){const v=state.claimed[id];if(!v)return null;if(typeof v==="string")return {date:v,kind:all.find(x=>x.id===id)?.kind||"每天领"};return v}
function claimActive(id){const r=claimRecord(id);if(!r)return false;if(r.kind==="每天领")return r.date===day();if(r.kind==="每月领")return r.date.slice(0,7)===month();return true}
function nextReset(k){if(k==="每天领")return "明天 0 点再来领";if(k==="每月领")return "下个月 1 日再来领";if(k==="新人送")return "新人福利通常只能领取一次";if(k==="限时羊毛")return "限时福利仅在活动期内可领";return "已记录"}
const navConfig={
 ai:{title:"AI 福利",caption:"AI 福利分类",items:[["all","全部 AI 福利"],["daily","每天领取"],["monthly","每月领取"],["new","新人福利"],["limited","限时福利"],["paid","付费福利"],["mine","我的羊毛裤"]]},
 games:{title:"游戏",caption:"游戏福利分类",items:[["all","全部游戏"],["permanent","永久免费"],["steam","Steam 喜加一"],["epic","Epic 喜加一"],["trial","免费试玩"],["discount","游戏折扣"],["historical","游戏史低"]]},
 software:{title:"软件",caption:"软件福利分类",items:[["all","全部软件"],["giveaway","软件限免"],["discount","软件折扣"],["historical","软件史低"],["permanent","永久免费软件"],["opensource","开源软件"],["trial","免费试用"]]},
 github:{title:"GitHub",caption:"GitHub 资源分类",items:[["all","全部开源项目"],["tools","好用工具"],["software","实用软件"],["prompt","Prompt 提示词"],["skill","Agent Skill"],["mcp","MCP 服务"]]}
};
const heroCopy={
 ai:["AI 免费额度，今天也有新发现。","对比 Token、免费模型、API 额度和新人福利，点开每条都能看到领取规则。"],
 games:["游戏羊毛，喜加一别错过。","直接看今天能领什么游戏、怎么玩、原价多少，以及还有多久结束。"],
 software:["给软件薅点优惠。","限时免费授权、折扣和许可证限制都写清楚，再决定要不要领。"],
 github:["把 GitHub 宝藏收进收藏夹。","实用工具、开源软件、Prompt、Skill 与 MCP 项目持续发现。"]
};
const GAME_SOURCES=[
 {id:"steam-free",name:"Steam 免费游戏",type:"官方商店",icon:"S",desc:"查看 Steam 免费游玩游戏目录，适合寻找长期免费的 PC 游戏。",url:"https://store.steampowered.com/genre/Free%20to%20Play/"},
 {id:"steam-deals",name:"Steam 特价",type:"官方商店",icon:"S",desc:"浏览 Steam 当前促销与打折游戏，具体价格和结束时间以商店页面为准。",url:"https://store.steampowered.com/search/?specials=1"},
 {id:"steamdb-free",name:"SteamDB 限时免费",type:"第三方活动索引",icon:"↗",desc:"追踪 Steam Free to Keep 与免费周末等活动，注意区分永久入库和临时试玩。",url:"https://steamdb.info/upcoming/free/"},
 {id:"epic-free",name:"Epic 免费游戏",type:"官方活动页",icon:"E",desc:"Epic Games Store 官方免费游戏活动入口，查看领取规则和活动期限。",url:"https://store.epicgames.com/zh-CN/free-games"},
 {id:"epic-sale",name:"Epic 游戏促销",type:"官方商店",icon:"E",desc:"查看 Epic 商店折扣活动和限时特价。",url:"https://store.epicgames.com/zh-CN/sales-and-specials"},
 {id:"steamdb-sales",name:"SteamDB 价格历史",type:"第三方价格工具",icon:"↗",desc:"辅助查看 Steam 折扣与历史价格；史低标签需要价格历史证据。",url:"https://steamdb.info/sales/"},
 {id:"gog-free",name:"GOG 免费游戏",type:"官方商店",icon:"G",desc:"查看 GOG 免费游戏目录与 DRM-free 游戏。",url:"https://www.gog.com/en/games?price=free"}
];
const SOFTWARE_SOURCES=[
 {id:"gotd",name:"Giveaway of the Day",type:"每日软件限免",icon:"G",desc:"每日限时免费软件活动；核对授权类型、领取期限和安装限制。",url:"https://www.giveawayoftheday.com/"},
 {id:"shareware",name:"SharewareOnSale",type:"软件限免 / 折扣",icon:"S",desc:"汇总付费软件促销与限时免费授权，活动细则以开发商页面为准。",url:"https://sharewareonsale.com/"},
 {id:"bitsdujour",name:"BitsDuJour",type:"软件优惠",icon:"B",desc:"软件折扣与限时优惠目录，购买前确认授权期限和适用版本。",url:"https://www.bitsdujour.com/"},
 {id:"oss",name:"GitHub 开源软件",type:"永久免费 / 开源",icon:"⌘",desc:"发现开源软件与替代工具；开源不等于没有使用或部署成本。",url:"https://github.com/topics/open-source"},
 {id:"foss",name:"Free Software",type:"免费软件目录",icon:"F",desc:"探索免费软件相关项目与资源，逐项核对许可证和下载来源。",url:"https://github.com/topics/free-software"}
];
const GH_SEARCH={
 prompt:{name:"Prompt 提示词",query:"awesome prompts",url:"https://github.com/search?q=awesome+prompts&type=repositories",desc:"寻找可复用的系统提示词、工作流提示词和提示词合集。"},
 skill:{name:"Agent Skill",query:"agent skills",url:"https://github.com/search?q=agent+skills&type=repositories",desc:"寻找可安装或复用的 Agent Skills、指令包和技能示例。"},
 mcp:{name:"MCP 服务",query:"MCP servers",url:"https://github.com/search?q=mcp+servers&type=repositories",desc:"寻找 Model Context Protocol 服务端、连接器和集成示例。"}
};
function renderSubnav(){
 const cfg=navConfig[section];$("#subCaption").textContent=cfg.caption;
 $("#sidebarSubnav").innerHTML=cfg.items.map(x=>'<button class="sub-item '+(sub===x[0]?"active":"")+'" data-sub="'+esc(x[0])+'">'+esc(x[1])+'</button>').join("");
 $("#sidebarSubnav").querySelectorAll("[data-sub]").forEach(b=>b.onclick=()=>selectSub(b.dataset.sub));
 document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.section===section));
}
function setSection(next){
 if(!navConfig[next])return;
 section=next;sub="all";if(next==="ai"){kind="全部";view="list";document.querySelectorAll(".tab").forEach(b=>b.classList.toggle("active",b.dataset.view==="list"));}renderSubnav();
 $("#breadcrumb").textContent=navConfig[section].title;
 $("#heroTitle").textContent=heroCopy[section][0];$("#heroDesc").textContent=heroCopy[section][1];
 $("#aiPanel").hidden=section!=="ai";$("#genericPanel").hidden=section==="ai";
 $("#globalSearch").placeholder=section==="ai"?"搜索平台、模型、额度、规则…":section==="github"?"搜索 GitHub 项目、语言、描述…":"搜索来源或关键词…";
 $("#appShell").classList.remove("sidebar-open");
 renderSection();
}
function selectSub(next){
 sub=next;renderSubnav();
 if(section==="ai"){
  const m={all:"全部",daily:"每天领",monthly:"每月领",new:"新人送",limited:"限时羊毛",paid:"付费福利"};
  kind=m[next]||"全部";view=next==="mine"?"mine":"list";
  document.querySelectorAll(".tab").forEach(b=>b.classList.toggle("active",b.dataset.view===view));
  renderTypes();renderVendors();renderAI();
 }else renderGeneric();
}
function renderTypes(){
 $("#typeFilters").innerHTML=["全部","每天领","每月领","新人送","限时羊毛","付费福利"].map(n=>'<button class="type '+(kind===n?"active":"")+'" data-k="'+esc(n)+'">'+esc(n)+"</button>").join("");
 $("#typeFilters").querySelectorAll("[data-k]").forEach(b=>b.onclick=()=>{kind=b.dataset.k;view="list";document.querySelectorAll(".tab").forEach(x=>x.classList.toggle("active",x.dataset.view==="list"));renderTypes();renderAI()});
}
function renderCounts(){
 const active=all.filter(x=>!state.hidden.includes(x.id));
 $("#mineCount").textContent=Object.keys(state.claimed).filter(id=>claimActive(id)).length;
 $("#allCount").textContent=active.length;
 $("#cnCount").textContent=active.filter(x=>["国内","国内/海外"].includes(x.region)).length;
 $("#overseasCount").textContent=active.filter(x=>["海外","国内/海外"].includes(x.region)).length;
 $("#navAiCount").textContent=active.length;$("#statAi").textContent=active.length;
 $("#navGameCount").textContent=gameOffers.filter(o=>offerStatus(o)==="active").length;
 $("#navSoftwareCount").textContent=softwareOffers.filter(o=>offerStatus(o)==="active").length;
 $("#statGames").textContent=gameOffers.filter(o=>offerStatus(o)==="active").length;
 $("#statSoftware").textContent=softwareOffers.filter(o=>offerStatus(o)==="active").length;
 const realGithubCount=projects.filter(isGithubRepo).length;$("#navGithubCount").textContent=realGithubCount;$("#statGithub").textContent=realGithubCount;
}
function renderVendors(){
 const counts={};all.filter(x=>!state.hidden.includes(x.id)).forEach(x=>{const n=x.vendor||"其他";counts[n]=(counts[n]||0)+1});
 const names=["全部",...Object.keys(counts).sort((a,b)=>counts[b]-counts[a])];
 $("#vendorChips").innerHTML=names.map(n=>'<button class="vendor '+(vendor===n?"active":"")+'" data-v="'+esc(n)+'">'+esc(n)+' <em>'+(n==="全部"?all.filter(x=>!state.hidden.includes(x.id)).length:counts[n])+"</em></button>").join("");
 $("#vendorChips").querySelectorAll("[data-v]").forEach(b=>b.onclick=()=>{vendor=b.dataset.v;renderVendors();renderAI()});
}
function filteredAI(){
 let rows=all.filter(x=>(kind==="全部"||x.kind===kind)&&(vendor==="全部"||x.vendor===vendor)&&(scope==="全部"||x.region===scope||x.region==="国内/海外")&&(!apiOnly||x.api)&&(!search||[x.name,x.vendor,x.description,x.models,x.quota,x.requirement].join(" ").toLowerCase().includes(search)));
 if(view==="mine")return rows.filter(x=>claimRecord(x.id)&&!state.hidden.includes(x.id));
 return rows.filter(x=>!state.hidden.includes(x.id));
}
function renderAI(){
 renderCounts();const rows=filteredAI();
 $("#listTitle").textContent=view==="mine"?"我的羊毛裤":kind==="全部"?"全部 AI 福利":kind;
 $("#resultCount").textContent="共 "+rows.length+" 条";
 $("#cards").innerHTML=rows.map(x=>{
  const claimed=claimActive(x.id),reset=claimed?nextReset(x.kind):"";
  return '<article class="card '+(claimed?"claimed-card":"")+'" data-id="'+esc(x.id)+'">'+
   '<div class="card-top"><div class="logo">'+esc(x.icon||"✦")+'</div><div class="card-title-wrap"><div class="card-name">'+esc(x.name)+'</div><div class="sub">'+(x.models_count>0?esc(x.models_count)+" 个模型可用":"模型目录待核实")+" · "+esc(x.verified_at||"待核实")+' 核实</div></div><span class="period '+(x.kind==="每天领"?"daily":"")+'">'+esc(x.kind)+'</span></div>'+
   '<div class="amount">'+(x.value_cny?'<span class="approx">约 ¥</span>'+esc(x.value_cny):esc(x.quota||"免费额度"))+'<small> '+esc(x.unit||"")+'</small></div>'+
   '<div class="desc">'+esc(x.description)+'</div><div class="models">能用：'+esc(x.models||"以官方页面为准")+'</div>'+
   '<div class="tags"><span class="tag">'+esc(x.region||"地区待核实")+'</span><span class="tag '+(x.api?"green":"")+'">'+(x.api?"能接 API":"仅软件内使用")+'</span><span class="tag">'+(x.card_required===null?"绑卡待核实":x.card_required?"需绑卡":"不用绑卡")+'</span><span class="tag">'+esc(x.requirement||"")+'</span></div>'+
   (claimed?'<div class="claim-status">✓ 已收进羊毛裤 · '+esc(reset)+'</div>':"")+
   '<div class="card-actions"><a class="claim" href="'+esc(x.claim_url||x.url||"#")+'" target="_blank" rel="noopener">去领取 ↗</a><button class="claimed" data-claim="'+esc(x.id)+'">'+(claimed?"取消已领":"记为已领")+'</button><button class="icon-btn" title="分享" data-share="'+esc(x.id)+'">↗</button><button class="icon-btn" title="隐藏这条福利" data-hide="'+esc(x.id)+'">⊘</button></div>'+
  '</article>';
 }).join("");
 $("#empty").hidden=rows.length>0;
 $("#empty").textContent=all.length?"没有符合条件的羊毛，试试其他筛选条件。":"AI 数据暂时无法加载，请稍后刷新。";
 $("#cards").querySelectorAll("[data-claim]").forEach(b=>b.onclick=()=>{const id=b.dataset.claim;if(claimActive(id))delete state.claimed[id];else state.claimed[id]={date:day(),kind:all.find(x=>x.id===id)?.kind||"每天领"};save();renderAI()});
 $("#cards").querySelectorAll("[data-hide]").forEach(b=>b.onclick=()=>{const id=b.dataset.hide;if(!state.hidden.includes(id))state.hidden.push(id);save();renderAI()});
 $("#cards").querySelectorAll("[data-share]").forEach(b=>b.onclick=()=>shareItem(all.find(x=>x.id===b.dataset.share)));
 $("#cards").querySelectorAll(".card").forEach(c=>c.onclick=e=>{if(e.target.closest("button,a"))return;detail(all.find(x=>x.id===c.dataset.id))});
}
function detail(x){
 if(!x)return;
 $("#detailBody").innerHTML='<h2>'+esc(x.name)+'</h2><div class="detail-amount">'+(x.value_cny?"约 ¥"+esc(x.value_cny):esc(x.quota||"免费额度"))+' <small>'+esc(x.unit||"")+'</small></div><p>'+esc(x.description)+'</p><div class="detail-meta"><b>提供方：</b>'+esc(x.vendor)+'<br><b>领取周期：</b>'+esc(x.kind)+'<br><b>额度：</b>'+esc(x.quota||"以官方账户显示为准")+'<br><b>可用模型：</b>'+esc(x.models||"以官方说明为准")+'<br><b>地区：</b>'+esc(x.region)+'<br><b>API：</b>'+(x.api?"支持":"不支持/未确认")+'<br><b>绑卡：</b>'+(x.card_required===null?"待核实":x.card_required?"需要":"不需要")+'<br><b>领取要求：</b>'+esc(x.requirement||"以官方页面为准")+'<br><b>重置规则：</b>'+esc(x.reset_rule||nextReset(x.kind))+'<br><b>核实日期：</b>'+esc(x.verified_at||"尚未核实")+'<br><b>信息状态：</b>'+esc(x.status||"待核实")+'<br><b>最近抓取：</b>'+esc(x.fetched_at_bj||"尚无快照")+'<br><b>官网快照状态：</b>'+esc(x.snapshot_status||"尚未抓取")+'<br><b>HTTP 状态：</b>'+esc(x.http_status||"未知")+'<br><b>明确截止时间（北京时间）：</b>'+esc(x.deadline_bj||"官方未公布/尚未核实")+'<br><b>页面证据：</b>'+(x.evidence_screenshot?'<a target="_blank" rel="noopener" href="'+esc(x.evidence_screenshot)+'">查看抓取截图 ↗</a>':"暂无截图")+'<br><b>官方说明：</b><a target="_blank" rel="noopener" href="'+esc(x.source_url||x.url||"#")+'">查看来源 ↗</a></div><a class="detail-link" href="'+esc(x.claim_url||x.url||"#")+'" target="_blank" rel="noopener">前往官方领取 ↗</a>';
 $("#detailDialog").showModal();
}
async function shareItem(x){
 if(!x)return;const url=x.claim_url||x.url||"";const text=x.name+" · "+(x.quota||"免费额度")+" "+url;
 if(navigator.share){try{await navigator.share({title:x.name,text,url})}catch(e){}}
 else if(navigator.clipboard){try{await navigator.clipboard.writeText(text);alert("领取信息已复制")}catch(e){alert(text)}}
 else alert(text);
}
function sourceCards(items){
 return items.map(x=>'<article class="source-card"><div class="source-top"><div class="source-icon">'+esc(x.icon)+'</div><div><div class="source-name">'+esc(x.name)+'</div><div class="source-type">'+esc(x.type)+'</div></div></div><p>'+esc(x.desc)+'</p><a href="'+esc(x.url)+'" target="_blank" rel="noopener">打开来源页面 ↗</a></article>').join("");
}

function remainingLabel(deadline){
 if(!deadline)return "";
 const ms=new Date(deadline).getTime()-Date.now();
 if(ms<=0)return "活动已结束";
 const mins=Math.floor(ms/60000),days=Math.floor(mins/1440),hours=Math.floor((mins%1440)/60),rest=mins%60;
 return days?`剩余 ${days} 天 ${hours} 小时`:`剩余 ${hours} 小时 ${rest} 分`;
}
function offerStatus(offer){
 const now=Date.now();
 if(offer.start_at_utc&&now<new Date(offer.start_at_utc).getTime())return "upcoming";
 if(offer.deadline_utc&&now>new Date(offer.deadline_utc).getTime())return "expired";
 return offer.status==="upcoming"?"upcoming":"active";
}
function filteredGameOffers(){
 let rows=gameOffers.filter(o=>offerStatus(o)!=="expired");
 if(sub==="epic")rows=rows.filter(o=>/epic/i.test(o.store||""));
 if(sub==="steam")rows=rows.filter(o=>/steam/i.test(o.store||""));
 if(sub==="permanent")rows=rows.filter(o=>o.offer_type==="永久免费");
 if(sub==="trial")rows=rows.filter(o=>o.offer_type==="免费试玩");
 if(sub==="discount")rows=rows.filter(o=>o.category==="discount");
 if(sub==="historical")rows=rows.filter(o=>o.is_historical_low===true);
 if(search)rows=rows.filter(o=>[o.name,o.store,o.summary,o.description,o.developer,(o.genres||[]).join(" "),(o.platform||[]).join(" ")].join(" ").toLowerCase().includes(search));
 return rows;
}
function gameOfferCards(items){
 return items.map(o=>{
  const tags=[...(o.genres||[]),...(o.platform||[])].slice(0,7);
  const highlights=(o.highlights||[]).slice(0,3);
  const claimLabel=/epic/i.test(o.store||"")?"立即去 Epic 领取 ↗":/steam/i.test(o.store||"")?"前往 Steam 领取 ↗":"立即去领取 ↗";
  return '<article class="offer-card">'+
   '<div class="offer-cover"><img src="'+esc(o.image_url||"")+'" alt="'+esc(o.name)+' 游戏画面" loading="lazy"><span class="offer-cover-tag">'+esc(o.offer_type||"游戏福利")+'</span></div>'+
   '<div class="offer-body"><div class="offer-meta"><span class="offer-status">'+(offerStatus(o)==="upcoming"?"即将开始":"限时免费 · 可领取")+'</span><span class="offer-store">'+esc(o.store)+'</span></div>'+
   '<h3>'+esc(o.name)+'</h3><p class="offer-summary">'+esc(o.summary||o.description)+'</p>'+
   '<div class="offer-tags">'+tags.map(t=>"<span>"+esc(t)+"</span>").join("")+'</div>'+
   '<div class="offer-highlights">'+highlights.map(t=>"<span>✓ "+esc(t)+"</span>").join("")+'</div>'+
   '<div class="offer-price-row"><strong class="offer-price-now">'+esc(o.current_price||"免费")+'</strong><span class="offer-price-old">'+esc(o.original_price||"原价待核实")+'</span><span class="offer-status">-'+Number(o.discount_percent||100)+'%</span></div>'+
   '<p class="offer-deadline">领取截止：'+esc(o.deadline_jst||o.deadline_bj||"官方未公布")+(o.deadline_utc?' <span class="offer-countdown">'+remainingLabel(o.deadline_utc)+'</span>':"")+'</p>'+
   '<p class="offer-platform">开发商：'+esc(o.developer||"未标注")+' · 平台：'+esc((o.platform||[]).join(" / ")||"以商店页面为准")+'</p>'+
   '<p class="offer-how"><b>怎么玩：</b>'+esc(o.description||"打开商店查看详情")+'<br><b>领取方式：</b>'+esc(o.how_to_claim||"前往商店查看领取规则")+'<br><b>注意：</b>'+esc(o.claim_note||"领取前确认商店价格为 0。")+'</p>'+
   '<div class="offer-actions"><a class="offer-claim" href="'+esc(o.claim_url||o.product_url||"#")+'" target="_blank" rel="noopener">'+claimLabel+'</a><a class="offer-source" href="'+esc(o.evidence_source_url||o.source_url||"#")+'" target="_blank" rel="noopener">官方详情 / 证据</a></div></div></article>';
 }).join("");
}

function currentGameSources(){
 if(sub==="permanent")return GAME_SOURCES.filter(x=>["steam-free","gog-free"].includes(x.id));
 if(sub==="steam")return GAME_SOURCES.filter(x=>["steamdb-free","steam-free"].includes(x.id));
 if(sub==="epic")return GAME_SOURCES.filter(x=>x.id==="epic-free");
 if(sub==="trial")return GAME_SOURCES.filter(x=>["steamdb-free","steam-free"].includes(x.id));
 if(sub==="discount")return GAME_SOURCES.filter(x=>["steam-deals","epic-sale"].includes(x.id));
 if(sub==="historical")return GAME_SOURCES.filter(x=>["steamdb-sales"].includes(x.id));
 return GAME_SOURCES;
}

function filteredSoftwareOffers(){
 let rows=softwareOffers.filter(o=>offerStatus(o)!=="expired");
 if(sub==="giveaway")rows=rows.filter(o=>o.category==="giveaway");
 if(sub==="discount")rows=rows.filter(o=>o.category==="discount");
 if(sub==="historical")rows=[];
 if(sub==="permanent"||sub==="opensource"||sub==="trial")rows=rows.filter(o=>o.category===sub);
 if(search)rows=rows.filter(o=>[o.name,o.store,o.summary,o.description,o.license_duration,o.license_note,(o.platform||[]).join(" ")].join(" ").toLowerCase().includes(search));
 return rows;
}
function softwareOfferCards(items){
 return items.map(o=>{
  const isFree=o.category==="giveaway";
  const icon=(o.name||"S").trim().slice(0,1).toUpperCase();
  const tags=[o.license_duration,...(o.platform||[])].filter(Boolean);
  const deadline=o.deadline_jst||o.deadline_bj||"官方未公布";
  return '<article class="software-offer-card"><div class="software-cover '+(isFree?"free":"sale")+'"><span class="software-cover-orbit"></span><b>'+esc(icon)+'</b><small>'+esc(o.offer_type||"软件福利")+'</small></div>'+
   '<div class="software-offer-body"><div class="offer-meta"><span class="offer-status">'+(isFree?"限时免费授权":"限时折扣")+'</span><span class="offer-store">'+esc(o.store)+'</span></div>'+
   '<h3>'+esc(o.name)+'</h3><p class="offer-summary">'+esc(o.summary||o.description)+'</p>'+
   '<div class="offer-tags">'+tags.map(t=>"<span>"+esc(t)+"</span>").join("")+'</div>'+
   '<div class="offer-price-row"><strong class="offer-price-now">'+esc(o.current_price||"免费")+'</strong>'+(o.original_price?'<span class="offer-price-old">'+esc(o.original_price)+'</span>':"")+(o.discount_percent?'<span class="offer-status">-'+Number(o.discount_percent)+'%</span>':"")+'</div>'+
   '<p class="offer-deadline">'+(o.deadline_jst?"领取截止："+esc(o.deadline_jst):"活动期限：官方未公布")+(o.deadline_utc?' <span class="offer-countdown">'+remainingLabel(o.deadline_utc)+'</span>':"")+'</p>'+
   '<p class="software-license"><b>授权说明：</b>'+esc(o.license_note||o.license_duration||"以活动页面为准")+'</p>'+
   '<p class="offer-how"><b>软件介绍：</b>'+esc(o.description||o.summary||"打开详情查看")+'<br><b>领取方式：</b>'+esc(o.how_to_claim||"打开活动页面查看领取步骤")+'</p>'+
   '<div class="offer-actions"><a class="offer-claim" href="'+esc(o.claim_url||o.product_url||"#")+'" target="_blank" rel="noopener">'+(isFree?"去领取授权 ↗":"查看优惠 ↗")+'</a><a class="offer-source" href="'+esc(o.source_url||"#")+'" target="_blank" rel="noopener">活动来源</a></div></div></article>';
 }).join("");
}

function currentSoftwareSources(){
 if(sub==="giveaway")return SOFTWARE_SOURCES.filter(x=>["gotd","shareware"].includes(x.id));
 if(sub==="discount"||sub==="historical")return SOFTWARE_SOURCES.filter(x=>["shareware","bitsdujour"].includes(x.id));
 if(sub==="permanent"||sub==="opensource")return SOFTWARE_SOURCES.filter(x=>["oss","foss"].includes(x.id));
 if(sub==="trial")return SOFTWARE_SOURCES.filter(x=>["gotd","shareware","bitsdujour"].includes(x.id));
 return SOFTWARE_SOURCES;
}
function isGithubRepo(p){
 const full=String(p.full_name||"");
 const url=String(p.url||"");
 return /^[A-Za-z0-9_.-]+\\/[A-Za-z0-9_.-]+$/.test(full) && /^https?:\\/\\/github\\.com\\/[A-Za-z0-9_.-]+\\/[A-Za-z0-9_.-]+\\/?$/i.test(url);
}
function projectText(p){return [p.name,p.full_name,p.description,p.language,(p.topics||[]).join(" "),p.category,p.license].join(" ").toLowerCase()}
function projectMatchesSub(p){
 const t=projectText(p), topics=(p.topics||[]).join(" ").toLowerCase();
 if(sub==="prompt")return /prompt|prompts|prompt-engineering/.test(t);
 if(sub==="skill")return /(^|[\\s-])skills?([\\s-]|$)|agent-skill|claude-skill|cursor-rule/.test(t);
 if(sub==="mcp")return /\\bmcp\\b|model-context-protocol/.test(t);
 if(sub==="software")return /desktop|application|app |software|client|editor|browser|file-manager|productivity|utility|utilities|工具|软件|客户端|桌面|效率/.test(t);
 if(sub==="tools")return !(/prompt|prompts|agent-skill|\\bmcp\\b|model-context-protocol/.test(t)) && /tool|developer|cli|automation|workflow|productivity|utility|utilities|工具|开发|效率/.test(t);
 return true;
}
function renderProjects(){
 // GitHub discovery must only contain real GitHub repositories; external web leads belong elsewhere.
 let list=projects.filter(isGithubRepo);
 if(sub!=="all")list=list.filter(projectMatchesSub);
 if(search)list=list.filter(p=>projectText(p).includes(search));
 list.sort((a,b)=>sort==="updated"?new Date(b.updated_at||0)-new Date(a.updated_at||0):Number(b.stars||0)-Number(a.stars||0));
 $("#genericMetric").textContent="已收录 "+list.length+" 个 GitHub 仓库";
 $("#sortWrap").hidden=false;$("#repoCards").hidden=false;
 $("#offerGrid").hidden=true;$("#softwareOfferGrid").hidden=true;$("#sourceLabel").hidden=true;$("#sourceGrid").hidden=true;
 $("#repoCards").innerHTML=list.map(p=>{
  const topics=(p.topics||[]).slice(0,5);
  const category=({AI:"AI / 人工智能",productivity:"效率工具",developer:"开发工具",other:"实用软件",magic:"开源项目",practical:"实用项目",fun:"趣味项目"})[p.category]||"GitHub 项目";
  const updated=p.updated_at?new Intl.DateTimeFormat("zh-CN",{year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(p.updated_at)):"未提供";
  const license=p.license&&p.license!=="NOASSERTION"?p.license:"许可证待确认";
  return '<article class="repo-card"><div class="repo-head"><div class="repo-mark">⌘</div><div class="repo-title"><strong>'+esc(p.name||p.full_name)+'</strong><small>'+esc(p.full_name)+'</small></div><span class="repo-tag">'+esc(category)+'</span></div><p>'+esc(p.description||"仓库暂未提供简介，打开 GitHub 查看 README 与使用说明。")+'</p><div class="repo-meta"><span>★ <b>'+Number(p.stars||0).toLocaleString("zh-CN")+'</b></span><span>语言 <b>'+esc(p.language||"未标注")+'</b></span><span>许可证 <b>'+esc(license)+'</b></span><span>更新 <b>'+esc(updated)+'</b></span></div><div class="repo-topics">'+topics.map(t=>"<span>"+esc(t)+"</span>").join("")+'</div><div class="repo-actions"><a class="repo-open" href="'+esc(p.url)+'" target="_blank" rel="noopener">查看仓库 ↗</a><a class="repo-readme" href="'+esc(p.url)+'/blob/HEAD/README.md" target="_blank" rel="noopener">阅读 README</a></div></article>';
 }).join("");
 if(list.length===0){
  $("#repoCards").hidden=true;$("#genericEmpty").hidden=false;
  const searchLink=GH_SEARCH[sub];
  $("#genericEmpty").innerHTML=(searchLink?"暂时没有收录到符合条件的 "+esc(searchLink.name)+" 仓库。<br><a href=\""+esc(searchLink.url)+"\" target=\"_blank\" rel=\"noopener\">去 GitHub 搜索 "+esc(searchLink.name)+" ↗</a>":"当前分类暂无匹配仓库。可以换一个分类或关键词。");
 }else $("#genericEmpty").hidden=true;
}
function renderGeneric(){
 $("#offerGrid").hidden=true;$("#softwareOfferGrid").hidden=true;$("#sourceLabel").hidden=true;
 const cfg=navConfig[section],item=cfg.items.find(x=>x[0]===sub)||cfg.items[0];
 $("#contentTitle").textContent=item[1];$("#genericKicker").textContent=section==="games"?"GAME FREEBIES":section==="software"?"SOFTWARE FREEBIES":"GITHUB DISCOVERY";
 $("#contentDesc").textContent=section==="games"?"永久免费、限时入库、免费试玩和价格优惠分开整理。":section==="software"?"免费授权、限时试用和付费折扣分开标注，避免混淆。":"直接浏览已发现的 GitHub 项目，或进入 Prompt、Skill、MCP 专项入口。";
 $("#genericBadge").textContent=section==="github"?"GitHub 项目发现":section==="games"?"游戏福利列表":section==="software"?"软件福利列表":"数据源";
 $("#genericNotice").querySelector("p").textContent=section==="games"?"这里展示游戏本体、玩法简介、平台、原价、当前免费价、领取截止和入库方式；免费试玩与永久入库会分开展示。":section==="software"?"这里展示具体软件与授权福利。卡片会标明软件用途、授权期限、原价参考、领取截止和限制；终身授权不等于终身免费升级。":"项目来自仓库现有 GitHub 发现数据。Star 和更新信息是发现线索，不代表项目质量、安全性或许可证已审核。Prompt、Skill、MCP 暂无收录时可直接查看 GitHub 搜索结果。";
 $("#genericEmpty").hidden=true;
 if(section==="games"){
  $("#sortWrap").hidden=true;$("#repoCards").hidden=true;$("#offerGrid").hidden=false;$("#softwareOfferGrid").hidden=true;$("#sourceGrid").hidden=false;$("#sourceLabel").hidden=false;
  const offers=filteredGameOffers();
  $("#genericMetric").textContent="当前展示 "+offers.length+" 条可核实游戏活动";
  $("#offerGrid").innerHTML=gameOfferCards(offers);
  $("#genericEmpty").hidden=offers.length>0;
  $("#genericEmpty").textContent="这个分类目前没有仍在活动期内、且已核实的具体游戏条目。发现新活动后会在这里展示游戏卡片，不会用来源链接冒充福利。";
  $("#sourceLabel").textContent="活动来源与更多优惠";
  const sources=currentGameSources();$("#sourceGrid").innerHTML=sourceCards(sources);
 }else if(section==="software"){
  $("#sortWrap").hidden=true;$("#repoCards").hidden=true;$("#offerGrid").hidden=true;$("#softwareOfferGrid").hidden=false;$("#sourceGrid").hidden=false;$("#sourceLabel").hidden=false;
  const offers=filteredSoftwareOffers();
  $("#genericMetric").textContent="当前展示 "+offers.length+" 条具体软件福利";
  $("#softwareOfferGrid").innerHTML=softwareOfferCards(offers);
  $("#genericEmpty").hidden=offers.length>0;
  $("#genericEmpty").textContent="这个分类目前没有仍在活动期内的已核实软件福利。若有新的限免或折扣，会直接以软件卡片展示。";
  $("#sourceLabel").textContent="软件活动来源";
  const sources=currentSoftwareSources();$("#sourceGrid").innerHTML=sourceCards(sources);
 }else{
  renderProjects();
  if(projects.length===0){$("#genericMetric").textContent="项目库暂不可用";$("#repoCards").hidden=true;$("#genericEmpty").hidden=false;$("#genericEmpty").textContent="GitHub 项目数据暂时无法加载，请稍后刷新。";}
 }
}
function renderSection(){if(section==="ai"){renderTypes();renderVendors();renderAI()}else renderGeneric()}
async function loadData(){
 const results=await Promise.allSettled([
  fetch("data/resources.json?t="+Date.now()).then(r=>{if(!r.ok)throw Error("AI data "+r.status);return r.json()}),
  fetch("../data/projects.json?t="+Date.now()).then(r=>{if(!r.ok)throw Error("GitHub data "+r.status);return r.json()}),
  fetch("data/game_offers.json?t="+Date.now()).then(r=>{if(!r.ok)throw Error("Game offers "+r.status);return r.json()}),
  fetch("data/software_offers.json?t="+Date.now()).then(r=>{if(!r.ok)throw Error("Software offers "+r.status);return r.json()})
 ]);
 if(results[0].status==="fulfilled")all=Array.isArray(results[0].value)?results[0].value:[];
 if(results[1].status==="fulfilled"){const v=results[1].value;projects=v.projects||[];projectMeta=v}
 if(results[2].status==="fulfilled")gameOffers=Array.isArray(results[2].value)?results[2].value:[];
 if(results[3].status==="fulfilled")softwareOffers=Array.isArray(results[3].value)?results[3].value:[];
 renderCounts();
 const aiDate=all.find(x=>x.fetched_at_bj)?.fetched_at_bj;
 const checked=[...gameOffers,...softwareOffers].map(x=>x.checked_at).filter(Boolean).sort().reverse()[0];
 const ghDate=projectMeta.generated_at;
 $("#lastSync").textContent=checked?"福利 "+new Intl.DateTimeFormat("zh-CN",{timeZone:"Asia/Tokyo",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"}).format(new Date(checked))+" JST":aiDate?"AI "+aiDate.slice(0,10):ghDate?"更新 "+ghDate.slice(0,10):"数据状态待更新";
 if(results[0].status!=="fulfilled"){$("#empty").hidden=false;$("#empty").textContent="AI 数据暂时加载失败，请刷新页面重试。"}
 renderSection();
}
document.querySelectorAll(".nav-item").forEach(b=>b.onclick=()=>setSection(b.dataset.section));
document.querySelectorAll(".tab").forEach(b=>b.onclick=()=>{view=b.dataset.view;document.querySelectorAll(".tab").forEach(x=>x.classList.toggle("active",x===b));renderAI()});
document.querySelectorAll(".scope").forEach(b=>b.onclick=()=>{scope=b.dataset.scope;document.querySelectorAll(".scope").forEach(x=>x.classList.toggle("active",x===b));renderAI()});
$("#apiOnly").onchange=e=>{apiOnly=e.target.checked;renderAI()};
$("#globalSearch").oninput=e=>{search=e.target.value.trim().toLowerCase();if(section==="ai")renderAI();else if(section==="github")renderProjects();else renderGeneric();};
$("#genericSort").onchange=e=>{sort=e.target.value;renderProjects()};
$("#mobileMenu").onclick=()=>$("#appShell").classList.toggle("sidebar-open");
$("#sidebarScrim").onclick=()=>$("#appShell").classList.remove("sidebar-open");
document.querySelectorAll("[data-close]").forEach(b=>b.onclick=()=>b.closest("dialog").close());
document.querySelectorAll("dialog").forEach(d=>d.addEventListener("click",e=>{if(e.target===d)d.close()}));
$("#todayDate").textContent=new Intl.DateTimeFormat("zh-CN",{timeZone:"Asia/Tokyo",month:"long",day:"numeric",weekday:"long"}).format(new Date()).toUpperCase();
renderSubnav();loadData();
