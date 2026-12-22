const $=s=>document.querySelector(s);
const STORAGE="ai-wool-list-v3";
let all=[],view="list",kind="全部",vendor="全部",scope="全部",apiOnly=false,search="";
let state=loadState();
function loadState(){try{return JSON.parse(localStorage.getItem(STORAGE))||{claimed:{},hidden:[]}}catch{return{claimed:{},hidden:[]}}}
function save(){localStorage.setItem(STORAGE,JSON.stringify(state))}
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const day=()=>new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Shanghai",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
const month=()=>day().slice(0,7);
function claimRecord(id){const v=state.claimed[id];if(!v)return null;if(typeof v==="string")return {date:v,kind:all.find(x=>x.id===id)?.kind||"每天领"};return v}
function claimActive(id){const r=claimRecord(id);if(!r)return false;if(r.kind==="每天领")return r.date===day();if(r.kind==="每月领")return r.date.slice(0,7)===month();return true}
function nextReset(kind){if(kind==="每天领")return "明天 0 点再来领";if(kind==="每月领")return "下个月 1 日再来领";if(kind==="新人送")return "新人福利通常只能领取一次";if(kind==="限时羊毛")return "限时福利仅在活动期内可领";return "已记录"}
function renderCounts(){const active=all.filter(x=>!state.hidden.includes(x.id));$("#mineCount").textContent=Object.keys(state.claimed).filter(id=>claimActive(id)).length;$("#allCount").textContent=active.length;$("#cnCount").textContent=active.filter(x=>["国内","国内/海外"].includes(x.region)).length;$("#overseasCount").textContent=active.filter(x=>["海外","国内/海外"].includes(x.region)).length}
function renderVendors(){const counts={};all.filter(x=>!state.hidden.includes(x.id)).forEach(x=>counts[x.vendor]=(counts[x.vendor]||0)+1);const names=["全部",...Object.keys(counts).sort((a,b)=>counts[b]-counts[a])];$("#vendorChips").innerHTML=names.map(n=>'<button class="vendor '+(vendor===n?"active":"")+'" data-v="'+esc(n)+'">'+esc(n)+' <em>'+(n==="全部"?all.filter(x=>!state.hidden.includes(x.id)).length:counts[n])+'</em></button>').join("");$("#vendorChips").querySelectorAll("[data-v]").forEach(b=>b.onclick=()=>{vendor=b.dataset.v;renderVendors();renderCards()})}
function renderTypes(){$("#typeFilters").innerHTML=["全部","每天领","每月领","新人送","限时羊毛","付费福利"].map(n=>'<button class="type '+(kind===n?"active":"")+'" data-k="'+n+'">'+n+'</button>').join("");$("#typeFilters").querySelectorAll("[data-k]").forEach(b=>b.onclick=()=>{kind=b.dataset.k;renderTypes();renderCards()})}
function filtered(){let rows=all.filter(x=>(kind==="全部"||x.kind===kind)&&(vendor==="全部"||x.vendor===vendor)&&(scope==="全部"||x.region===scope||x.region==="国内/海外")&&(!apiOnly||x.api)&&(!search||[x.name,x.vendor,x.description,x.models,x.quota,x.requirement].join(" ").toLowerCase().includes(search)));if(view==="mine")return rows.filter(x=>claimRecord(x.id)&&!state.hidden.includes(x.id));return rows.filter(x=>!state.hidden.includes(x.id))}
function renderCards(){
 const rows=filtered();
 $("#listTitle").textContent=view==="mine"?"我的羊毛裤":kind==="全部"?"全部羊毛":kind;
 $("#resultCount").textContent="共 "+rows.length+" 条";
 $("#cards").innerHTML=rows.map(x=>{
  const claimed=claimActive(x.id),reset=claimed?nextReset(x.kind):"";
  return `<article class="card ${claimed?"claimed-card":""}" data-id="${esc(x.id)}">
   <div class="card-top"><div class="logo">${esc(x.icon||"✦")}</div><div class="card-title-wrap"><div class="card-name">${esc(x.name)}</div><div class="sub">${x.models_count>0?esc(x.models_count)+" 个模型可用":"模型目录待核实"} · ${esc(x.verified_at||"待核实")} 核实</div></div><span class="period ${x.kind==="每天领"?"daily":""}">${esc(x.kind)}</span></div>
   <div class="amount">${x.value_cny?'<span class="approx">约 ¥</span>'+esc(x.value_cny):esc(x.quota||"免费额度")}<small> ${esc(x.unit||"")}</small></div>
   <div class="desc">${esc(x.description)}</div><div class="models">能用：${esc(x.models||"以官方页面为准")}</div>
   <div class="tags"><span class="tag">${esc(x.region)}</span><span class="tag ${x.api?"green":""}">${x.api?"能接 API":"仅软件内使用"}</span><span class="tag">${x.card_required===null?"绑卡待核实":x.card_required?"需绑卡":"不用绑卡"}</span><span class="tag">${esc(x.requirement||"")}</span></div>
   ${claimed?'<div class="claim-status">✓ 已收进羊毛裤 · '+esc(reset)+'</div>':""}
   <div class="card-actions"><a class="claim" href="${esc(x.claim_url||x.url)}" target="_blank" rel="noopener">去领取</a><button class="claimed" data-claim="${esc(x.id)}">${claimed?"取消已领":"记为已领"}</button><button class="icon-btn" title="分享" data-share="${esc(x.id)}">↗</button><button class="icon-btn" title="隐藏这条羊毛" data-hide="${esc(x.id)}">⊘</button></div>
  </article>`;
 }).join("");
 $("#empty").hidden=rows.length>0;
 $("#cards").querySelectorAll("[data-claim]").forEach(b=>b.onclick=()=>{const id=b.dataset.claim;if(claimActive(id))delete state.claimed[id];else state.claimed[id]={date:day(),kind:all.find(x=>x.id===id)?.kind||"每天领"};save();renderAll()});
 $("#cards").querySelectorAll("[data-hide]").forEach(b=>b.onclick=()=>{const id=b.dataset.hide;if(!state.hidden.includes(id))state.hidden.push(id);save();renderAll()});
 $("#cards").querySelectorAll("[data-share]").forEach(b=>b.onclick=()=>shareItem(all.find(x=>x.id===b.dataset.share)));
 $("#cards").querySelectorAll(".card").forEach(c=>c.onclick=e=>{if(e.target.closest("button,a"))return;detail(all.find(x=>x.id===c.dataset.id))});
}
function detail(x){if(!x)return;$("#detailBody").innerHTML='<h2>'+esc(x.name)+'</h2><div class="detail-amount">'+(x.value_cny?"约 ¥"+esc(x.value_cny):esc(x.quota||"免费额度"))+' <small>'+esc(x.unit||"")+'</small></div><p>'+esc(x.description)+'</p><div class="detail-meta"><b>提供方：</b>'+esc(x.vendor)+'<br><b>领取周期：</b>'+esc(x.kind)+'<br><b>额度：</b>'+esc(x.quota||"以官方账户显示为准")+'<br><b>可用模型：</b>'+esc(x.models||"以官方说明为准")+'<br><b>地区：</b>'+esc(x.region)+'<br><b>API：</b>'+(x.api?"支持":"不支持/未确认")+'<br><b>绑卡：</b>'+(x.card_required===null?"待核实":x.card_required?"需要":"不需要")+'<br><b>领取要求：</b>'+esc(x.requirement||"以官方页面为准")+'<br><b>重置规则：</b>'+esc(x.reset_rule||nextReset(x.kind))+'<br><b>核实日期：</b>'+esc(x.verified_at||"尚未核实")+'<br><b>信息状态：</b>'+esc(x.status||"待核实")+'<br><b>最近抓取：</b>'+esc(x.fetched_at_bj||"尚无快照")+'<br><b>官网快照状态：</b>'+esc(x.snapshot_status||"尚未抓取")+'<br><b>HTTP 状态：</b>'+esc(x.http_status||"未知")+'<br><b>明确截止时间（北京时间）：</b>'+esc(x.deadline_bj||"官方未公布/尚未核实")+'<br><b>页面证据：</b>'+(x.evidence_screenshot?'<a target="_blank" rel="noopener" href="'+esc(x.evidence_screenshot)+'">查看抓取截图 ↗</a>':"暂无截图")+'<br><b>官方说明：</b><a target="_blank" rel="noopener" href="'+esc(x.source_url||x.url)+'">查看来源 ↗</a></div><a class="detail-link" href="'+esc(x.claim_url||x.url)+'" target="_blank" rel="noopener">前往官方领取 ↗</a>';$("#detailDialog").showModal()}
async function shareItem(x){if(!x)return;const url=x.claim_url||x.url;const text=x.name+" · "+(x.quota||"免费额度")+" "+url;if(navigator.share){try{await navigator.share({title:x.name,text,url})}catch{}}else if(navigator.clipboard){await navigator.clipboard.writeText(text);alert("领取信息已复制")}}
function renderAll(){renderCounts();renderCards()}
$("#search").oninput=e=>{search=e.target.value.trim().toLowerCase();renderCards()};
$("#apiOnly").onchange=e=>{apiOnly=e.target.checked;renderCards()};
document.querySelectorAll(".scope").forEach(b=>b.onclick=()=>{scope=b.dataset.scope;document.querySelectorAll(".scope").forEach(x=>x.classList.toggle("active",x===b));renderCards()});
document.querySelectorAll(".tab").forEach(b=>b.onclick=()=>{view=b.dataset.view;document.querySelectorAll(".tab").forEach(x=>x.classList.toggle("active",x===b));renderCards()});
document.querySelectorAll("[data-close]").forEach(b=>b.onclick=()=>b.closest("dialog").close());
document.querySelectorAll("dialog").forEach(d=>d.addEventListener("click",e=>{if(e.target===d)d.close()}));
async function init(){try{const r=await fetch("data/resources.json");if(!r.ok)throw new Error("资源加载失败");all=await r.json()}catch(e){all=[];$("#empty").hidden=false;$("#empty").textContent="羊毛数据暂时加载失败，请刷新页面重试。"}renderTypes();renderVendors();renderAll()}
init();