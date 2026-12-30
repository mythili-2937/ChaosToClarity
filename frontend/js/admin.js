import {request} from "./api.js";
const el=id=>document.getElementById(id);
const titles={uploads:"Uploads",analyses:"AI requests",demos:"Demos",signups:"Sign-ups"};
const editor=el("editor"), form=el("limits");
let overview, metric="uploads", page=1, search="", selected=null, serial=0;
function node(tag,text,cls){
  const n=document.createElement(tag);
  n.textContent=text;
  if(cls) n.className=cls;
  return n;
}
function button(label,handler){
  const b=node("button",label,"pill");
  b.type="button";
  b.onclick=handler;
  return b;
}
function date(day){
  return new Date(day*1000).toLocaleDateString("en-GB",{day:"numeric",month:"short",timeZone:"UTC"});
}
function fail(e){
  if(e.status===401 || e.status===403){
    editor.close();
    el("panel").hidden=true;
    el("notice").textContent="Sign in with an administrator account to continue.";
  }else el(editor.open?"error":"notice").textContent=e.message;
}
function plot(){
  const rows=overview.history;
  const series=el("series");
  series.replaceChildren();
  for(const [key,label] of Object.entries(titles)){
    const b=button(label,()=>{metric=key; plot();});
    b.setAttribute("aria-pressed",String(key===metric));
    b.append(node("strong",rows.reduce((total,r)=>total+r[key],0).toLocaleString()));
    series.append(b);
  }
  const svg=(tag,attrs={})=>{
    const item=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [k,v] of Object.entries(attrs)) item.setAttribute(k,String(v));
    return item;
  };
  const chart=svg("svg",{viewBox:"0 0 700 156",preserveAspectRatio:"none",role:"img",
    "aria-label":titles[metric]+" by day. Exact values in the daily counts table."});
  const max=Math.max(1,...rows.map(row=>row[metric])),step=700/rows.length;
  rows.forEach((row,i)=>{
    const height=150*row[metric]/max;
    const bar=svg("rect",{x:step*(i+.1),width:step*.8,y:154-Math.max(2,height),
      height:Math.max(2,height),rx:Math.min(8,step*.25),
      fill:row[metric]?"var(--dark)":"var(--blue)"});
    const tip=svg("title");
    tip.textContent=date(row.day)+" · "+row[metric];
    bar.append(tip); chart.append(bar);
  });
  el("chart").replaceChildren(chart);
  el("dates").replaceChildren(node("span",date(rows[0].day)),node("span","Daily peak · "+Math.max(...rows.map(r=>r[metric]))),node("span","Today"));
}
function render(){
  const d=overview;
  const cards=[
    ["Accounts",d.users,d.verified+" verified"],
    ["Signed in",d.signed_in,"Unexpired sessions by user"],
    ["Suspended",d.suspended,"Access paused"],
    ["Stored documents",d.documents,"Includes active demos"]
  ];
  el("metrics").replaceChildren(...cards.map(([label,value,note])=>{
    const card=node("article",label,"card");
    card.append(node("strong",value),node("small",note));
    return card;
  }));
  el("signins").replaceChildren(...[
    [d.security.enrolled,"2FA enabled"],[d.security.successful,"Successful sign-ins"],
    [d.security.denied,"Sign-ins denied"],[d.security.failed_codes,"Failed second factors"],
    [d.security.unusual,"Unusual sign-ins"],[d.security.lockouts,"Temporary locks"],
    [d.security.failed_alerts,"Undelivered alerts"]
  ].map(([count,label])=>node("strong",count+" · "+label)));
  const limit=d.limits.site_limit;
  el("remaining").textContent=Math.max(0,limit-d.site_used).toLocaleString()+" left";
  el("meter").max=limit||1; el("meter").value=d.site_used;
  el("spent").textContent=d.site_used+" of "+limit+" used today";
  el("baseline").textContent=d.limits.uploads+" uploads · "+d.limits.analyses+" AI analyses per user";
  el("days").replaceChildren(...[...d.history].reverse().map(r=>{
    const tr=node("tr","");
    tr.append(node("td",date(r.day)),...Object.keys(titles).map(k=>node("td",r[k])));
    return tr;
  }));
  plot();
  el("audit").textContent=d.events.length?"":"No admin actions yet.";
  for(const e of d.events){
    const div=node("div","","row");
    div.append(node("span",e.actor+" → "+e.target+" · "+e.action),node("time",new Date(e.stamp).toLocaleString()));
    el("audit").append(div);
  }
}
function directory(data){
  el("members").textContent=data.users.length?"":"No matching users.";
  for(const u of data.users){
    const row=node("div","","member");
    function cell(value,caption){
      const div=node("div","");
      div.append(node("strong",value),node("small",caption));return div;
    }
    row.append(cell(u.username,(u.suspended?"Suspended":u.locked_until?"Temporarily locked":"Active")+" · "+(u.verified?"Verified":"Unverified")),
      cell(u.uploads_used+" / "+u.uploads,"Uploads today"),
      cell(u.analyses_used+" / "+u.analyses,"AI today"));
    if(u.admin) row.append(node("strong","Admin"));
    else row.append(button("Manage",()=>edit(u)));
    el("members").append(row);
  }
  el("page").textContent="Page "+page;
  el("prev").disabled=page===1;
  el("next").disabled=!data.more;
}
async function refresh(note=""){
  const ticket=++serial;
  try{
    const [d,list]=await Promise.all([
      request("/admin/overview?days="+el("range").value),
      request("/admin/users?"+new URLSearchParams({search,page}))]);
    if(ticket!==serial) return;
    overview=d; render(); directory(list);
    el("panel").hidden=false;
    el("notice").textContent=note;
  }catch(e){if(ticket===serial) fail(e);}
}
function edit(user){
  selected=user;
  el("error").textContent="";
  el("title").textContent=user?user.username:"Site limits";
  el("info").textContent=user?(user.custom?"Custom limits":"Using site defaults")+
    " · "+(user.suspended?"Suspended":"Active"):"Defaults apply to users without custom limits. The site cap covers every account.";
  el("site").hidden=!!user;
  form.elements.site_limit.disabled=!!user;
  for(const input of form.querySelectorAll("input")) input.value=(user||overview.limits)[input.name]??0;
  const actions=el("actions");
  actions.replaceChildren();
  function action(label,key,prompt){
    actions.append(button(label,()=>{
      if(confirm(prompt)) save(key);
    }));
  }
  if(user){
    if(user.locked_until){
      el("info").textContent="Sign-in locked until "+new Date(user.locked_until*1000).toLocaleString();
      action("Clear login lock","unlock","Remove the temporary lock? This does not change 2FA or suspension.");
    }
    if(user.custom) action("Use defaults","inherit","Remove this user’s custom limits?");
    action("Reset usage","reset","Reset today’s personal upload and AI counters? Site usage and analytics stay unchanged.");
    action("Sign out everywhere","logout","End all sessions for "+user.username+"?");
    if(user.suspended) action("Reactivate","reactivate","Allow "+user.username+" to sign in again?");
    else action("Suspend","suspend","Block sign-in and end all sessions for "+user.username+"?");
  }else action("Restore environment settings","inherit","Remove the site overrides and use the server configuration?");
  editor.showModal();
}
async function save(action,data){
  const path=selected?"/admin/users/"+selected.id+(action==="limits"?"/limits":"/actions/"+action):
    "/admin/limits"+(action==="inherit"?"/inherit":"");
  const controls=editor.querySelectorAll("button");
  controls.forEach(b=>b.disabled=true);
  try{
    await request(path,{method:"POST",data});
    editor.close();
    await refresh("Changes saved.");
  }catch(e){fail(e);}
  finally{controls.forEach(b=>b.disabled=false);}
}
form.onsubmit=e=>{
  e.preventDefault();
  const data=Object.fromEntries([...new FormData(form)].map(([k,v])=>[k,Number(v)]));
  if(selected || confirm("Update daily defaults and the site-wide AI cap?")) save("limits",data);
};
el("search").onsubmit=e=>{e.preventDefault();page=1;search=el("term").value;refresh();};
el("prev").onclick=()=>{page=Math.max(1,page-1);refresh();};
el("next").onclick=()=>{page++;refresh();};
el("cancel").onclick=()=>editor.close();
el("defaults").onclick=()=>edit(null);
el("refresh").onclick=()=>refresh("Updated just now.");
el("range").onchange=()=>refresh();
await refresh();

// Polling respects tab visibility and never renews the session's idle timer.
let paused=false, polling=false, lastCheck=0;
async function monitor(force=false){
  if(polling||el("panel").hidden||(!force&&(paused||document.hidden)))return;
  polling=true;
  el("verify").disabled=true;
  const check=force||Date.now()-lastCheck>=60000;
  const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),20000);
  try{
    const data=await request("/admin/security?verify="+check,{signal:abort.signal});
    const clock=t=>new Date(t).toLocaleTimeString();
    el("connection").textContent=(paused?"Paused":"Updates every 5 seconds")+" · Last update "+clock(data.stamp);
    el("signals").replaceChildren();
    for(const [value,label] of [[data.denied,"Failed sign-ins / codes"],[data.unusual,"Unusual sign-ins"],[data.locks,"Temporary locks"],[data.failures,"Undelivered alerts · current"]]){
      const card=node("div","",value?"attention":"");
      card.append(node("strong",String(value)),label);
      el("signals").append(card);
    }
    if(data.integrity){
      const info=data.integrity;
      lastCheck=Date.now();
      el("seal").className=info.valid?"good":"attention";
      el("seal").textContent=(info.valid?"Audit verified · "+info.checked+" links · "+info.retained+" retained events":
        "Integrity check failed. Treat activity as unverified. Preserve a database snapshot and investigate.")+" · "+clock(info.stamp);
    }
    const feed=el("stream"),scroll=feed.scrollTop;
    feed.textContent=data.events.length?"":"No recent events.";
    for(const event of data.events){
      const item=node("div","","row");
      item.append(node("span",event.kind),node("small",event.source+" · "+clock(event.stamp)));
      feed.append(item);
    }
    feed.scrollTop=scroll;
  }catch(e){
    el("connection").textContent="Disconnected · Data may be stale. Retrying when live.";
    el("seal").className="attention";
    el("seal").textContent="Audit status unavailable";
    lastCheck=0;
    if(e.status===401||e.status===403)fail(e);
  }finally{
    clearTimeout(timer);
    polling=false;
    el("verify").disabled=false;
  }
}
el("pause").onclick=()=>{
  paused=!paused;
  el("pause").textContent=paused?"Resume updates":"Pause updates";
  if(paused)el("connection").textContent="Updates paused.";
  else monitor(true);
};
el("verify").onclick=()=>monitor(true);
document.addEventListener("visibilitychange",()=>monitor());
setInterval(()=>monitor(),5000);
monitor();
