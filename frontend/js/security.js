import {request} from "./api.js";
const el=id=>document.getElementById(id);
const modal=el("editor"), form=el("change"), fields=form.elements;
let status,mode;
const call=(action="",data)=>request("/account/security"+action,data?{method:"POST",data}:{});
const titles={trust:"Trust this browser",setup:"Set up authenticator",enable:"Connect your app",regenerate:"Replace recovery codes",disable:"Turn off 2FA",password:"Change password"};
const when=stamp=>new Date(stamp).toLocaleString();
function node(tag,text,cls=""){
  const n=document.createElement(tag);
  n.textContent=text;
  n.className=cls;
  return n;
}
function problem(e){
  el(modal.open?"error":"notice").textContent=e.status===403?"Check your password and permissions.":e.message;
}
function row(parent,title,detail){
  const line=node("div","","file-row"), info=node("div",title);
  info.append(node("small",detail));line.append(info);
  el(parent).append(line);
  return line;
}
async function revoke(id){
  if(!confirm(id==="others"?"End all other sessions?":"End this session?")) return;
  try{await call("/sessions/"+id,{});await refresh("Sessions updated.");}catch(e){problem(e);}
}
async function refresh(text=""){
  const [s,me]=await Promise.all([call(),request("/account/me")]);
  status=s;
  el("notice").textContent=text;
  el("security").hidden=false;
  el("factor").textContent=s.enabled?"Enabled":"Off";
  el("description").textContent=s.enabled?
    s.remaining+" recovery codes remaining. "+(me.admin_requires_2fa?"Required for administrator access.":"Use a fresh code for each sign-in."):
    "Add a second check with an authenticator app. Save your recovery codes in case you lose your phone.";
  el("setup").hidden=s.enabled;
  el("disable").hidden=!s.enabled||me.admin_requires_2fa;
  el("regenerate").hidden=!s.enabled;
  el("delivery").textContent=!s.alerts_enabled?"Verify your email in Account to receive security alerts.":
    s.local_preview?"Local mode · Alert previews are saved in uploads/mail-preview.":"Alerts go to your verified email address.";
  el("guard").textContent=s.locked_until?"New sign-ins paused until "+when(s.locked_until*1000)+".":"No active sign-in lock.";
  const warnings=s.events.filter(e=>e.kind.startsWith("Unusual sign-in")||e.kind==="Temporary sign-in lock");
  el("unusual").textContent=warnings.length?"":"No warnings in recent activity.";
  for(const e of warnings.slice(0,3))row("unusual",e.kind,[when(e.stamp),e.device,e.network].join(" · "));
  el("policy").textContent="Up to "+s.limit+" sessions. Idle timeout "+Math.ceil(s.idle/60)+" min. Each session lasts at most 12 hours.";
  el("browsers").textContent=s.trusted.length?"":"No trusted browsers.";
  el("trust").hidden=s.trusted.some(b=>b.current);
  el("trust").disabled=s.trusted.length>=10;
  for(const b of s.trusted){
    const line=row("browsers",b.device+(b.current?" · This browser":""),
      "Last sign-in or approval "+when(b.seen*1000)+" · Trust expires "+when(b.expires*1000));
    const remove=node("button","Forget","pill");
    remove.onclick=async()=>{
      if(!confirm("Forget this browser and end its linked remote sessions? Your current session stays open."))return;
      try{await call("/devices/"+b.id,{});await refresh("Browser forgotten.");}catch(e){problem(e);}
    };
    line.append(remove);
  }
  el("sessions").replaceChildren();
  el("others").disabled=s.sessions.length<=1;
  for(const session of s.sessions){
    const r=row("sessions",session.device||"Earlier session",
      [session.trusted?"Trusted":"",session.network,session.last_seen?"Last active "+when(session.last_seen*1000):"",session.started?"Started "+when(session.started*1000):"","Expires "+when(session.expires*1000)].filter(Boolean).join(" · "));
    if(session.current) r.append(node("span","This session","current"));
    else if(session.id){
      const button=node("button","Sign out","pill");
      button.onclick=()=>revoke(session.id);
      r.append(button);
    }
  }
  await audit(1,"");
  el("term").value="";
}
let page=1,term="",displayed=[],serial=0;
async function audit(number,query){
  const id=++serial;
  const log=await call("/audit?page="+number+"&search="+encodeURIComponent(query));
  if(id!==serial)return;
  page=number;term=query;displayed=log.events;
  el("prev").disabled=page===1;
  el("next").disabled=!log.more;
  el("page").textContent="Page "+page;
  el("save-log").disabled=!displayed.length;
  el("events").textContent=displayed.length?"":"No matching activity.";
  for(const event of displayed)row("events",event.kind,[when(event.stamp),event.device,event.network].filter(Boolean).join(" · "));
}
el("filter").onsubmit=e=>{e.preventDefault();audit(1,el("term").value.trim()).catch(problem);};
el("prev").onclick=()=>audit(page-1,term).catch(problem);
el("next").onclick=()=>audit(page+1,term).catch(problem);
el("save-log").onclick=()=>{
  const a=document.createElement("a");
  a.download="security-audit-"+page+".json";
  a.href=URL.createObjectURL(new Blob([JSON.stringify(displayed,null,2)],{type:"application/json"}));
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
function field(input,visible){
  input.parentElement.hidden=!visible;
  input.disabled=!visible;
}
function clearPair(){
  el("pair").hidden=true;
  el("seed").textContent="";
  el("qr").removeAttribute("src");
}
function edit(next){
  mode=next;
  el("title").textContent=titles[next];
  el("error").textContent="";
  field(fields.new_password,next==="password");
  field(fields.confirm,next==="password");
  field(fields.code,status.enabled||next==="enable");
  el("code-label").textContent=next==="enable"?"Six-digit authenticator code":"Authenticator or single-use recovery code";
  el("hint").textContent={
    trust:"Confirm your identity to recognize this browser for 30 days.",
    setup:"Confirm your password to create a private QR code.",
    enable:"Save your recovery codes on the next screen. Other sessions will end.",
    regenerate:"Existing codes will stop working. Your other sessions will end.",
    disable:"This removes your second factor, invalidates all recovery codes and ends your other sessions.",
    password:"Use a new password of 12–128 characters. Other sessions will end."
  }[next];
  el("submit").textContent=next==="setup"?"Show QR code":next==="enable"?"Enable 2FA":titles[next];
  if(!modal.open) modal.showModal();
}
for(const action of ["trust","setup","regenerate","disable","password"]) el(action).onclick=()=>edit(action);
el("reload").onclick=()=>refresh("Activity updated.").catch(problem);
el("others").onclick=()=>revoke("others");
el("cancel").onclick=()=>modal.close();
el("done").onclick=()=>modal.close();
el("save").onclick=()=>{
  const codes=[...el("codes").children].map(c=>c.textContent).join("\n");
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([codes],{type:"text/plain"}));
  a.download="ChaosToClarity-recovery.txt";
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
function scrub(){
  clearPair();
  el("codes").replaceChildren();
  el("backup").hidden=true;
  el("cancel").hidden=false;
  form.reset();
  form.hidden=false;
  el("error").textContent="";
}
modal.onclose=scrub;
modal.oncancel=e=>{if(!el("backup").hidden || el("submit").disabled) e.preventDefault();};
window.addEventListener("pagehide",scrub);
form.onsubmit=async e=>{
  e.preventDefault();
  const data=Object.fromEntries(new FormData(form));
  if(data.new_password && (data.new_password!==data.confirm||data.password===data.new_password)){
    el("error").textContent="Choose a different password and enter it twice.";return;
  }
  delete data.confirm;
  el("submit").disabled=el("cancel").disabled=true;
  try{
    const result=await call("/"+mode,data);
    if(mode==="setup"){
      el("pair").hidden=false;
      el("qr").src=result.qr;
      el("seed").textContent=result.secret;
      edit("enable");fields.code.focus();
      return;
    }
    clearPair();form.reset();el("error").textContent="";
    if(result.codes.length){
      form.hidden=true;
      el("backup").hidden=false;
      el("cancel").hidden=true;
      el("title").textContent="Save your recovery codes";
      el("codes").replaceChildren(...result.codes.map(c=>node("code",c)));
      modal.scrollTop=0;
    }else modal.close();
    await refresh("Security settings updated.");
  }catch(e){fields.code.value="";problem(e);}
  finally{el("submit").disabled=el("cancel").disabled=false;}
};
try{await refresh();}catch(e){if(e.status===401) location.replace("/account.html");else problem(e);}
