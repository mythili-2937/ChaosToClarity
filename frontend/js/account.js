import {request} from "./api.js";
import {remember} from "./state.js";
const el = id => document.getElementById(id);
const api = (path,method="GET",data) => request("/account/"+path,{method,data});
const match=location.hash.match(/^#(verify|reset|link)=([A-Za-z0-9_-]{43})$/);
window.addEventListener("hashchange",()=>{
  if(/^#(verify|reset|link)=/.test(location.hash)) location.reload();
});
if (match) history.replaceState(null, "", "/account.html");
const form=el("credentials");
const modes={
  login:["Sign in","Access your documents and daily usage.","username password","Sign in"],
  signup:["Verify your email","We’ll send a link to finish creating your account. It expires in 30 minutes.","email","Send verification link"],
  forgot:["Forgot password?","Enter your verified email to request a reset link. It expires in 15 minutes.","email","Send reset link"],
  verify:["Finish registration","Choose a username and a unique password to verify your email and create your account.","username password confirm","Create account"],
  reset:["Choose a new password","Saving the password signs you out on every device.","password confirm","Reset password"],
  attach:["Add a recovery email","Open the verification link in this browser while signed in.","email","Send verification link"],
  link:["Verify recovery email","Enter your current password to confirm the address for your signed-in account.","password","Verify email"]
};
let mode="login";
function show(next){
  mode=next;
  guest();
  form.reset();
  const [heading,text,fields,action]=modes[mode];
  el("heading").textContent=heading;
  el("intro").textContent=text;
  el("notice").textContent="";
  for (const input of form.querySelectorAll("input")){
    input.disabled=!fields.split(" ").includes(input.name);
    input.parentElement.hidden=input.disabled;
  }
  form.elements.password.autocomplete=fields.includes("confirm")?"new-password":"current-password";
  el("submit").textContent=action;
  el("switch").textContent=mode==="login"?"Create an account":
    ["link","attach"].includes(mode)?"Back to account":"Back to sign in";
  el("forgot").hidden=mode!=="login";
}
function message(e) {
  el("notice").textContent = e.code==="INVALID_CODE" || e.code==="SECOND_FACTOR" ? e.message : e.status === 401 ? "Check your username and password." : e.message;
}
function guest() {
  el("entry").hidden=false;
  el("member").hidden=true;
}
function notifyLogout(){
  try {
    localStorage.setItem("ctc.logout",String(Date.now()));
    localStorage.removeItem("ctc.logout");
  }catch{}
}
function leave(){
  remember(null);
  notifyLogout();
  location.replace("/account.html");
}
function button(text, fn) {
  const b=document.createElement("button");
  b.className="pill";
  b.textContent=text;
  b.onclick=fn;
  return b;
}
async function load(){
  const me=await api("me");
  el("user").textContent=me.username;
  el("email-status").textContent=me.email?"Verified · "+me.email:"Add an email for password recovery.";
  el("add-email").hidden=!!me.email;
  el("entry").hidden=true;
  el("member").hidden=false;
  const needs=me.admin_requires_2fa && !me.two_factor;
  el("security-link").textContent=needs?"Set up 2FA for admin access ↗":"Account security ↗";
  el("admin-link").hidden=!me.is_admin || needs;
  el("delete-code").hidden=!me.two_factor;
  el("close-account").elements.code.disabled=!me.two_factor;
  el("usage").replaceChildren();
  for(const [kind,{used,limit}] of Object.entries(me.usage)){
    const label=document.createElement("label");
    label.textContent=(kind==="uploads"?"Uploads":"AI analyses")+" · "+used+" / "+limit;
    const bar=document.createElement("progress");
    bar.max=limit||1; bar.value=used;
    label.append(bar); el("usage").append(label);
  }
  el("files").textContent=me.documents.length?"":"No active documents yet.";
  for(const {file,expires} of me.documents){
    const row=document.createElement("div"), title=document.createElement("div"), note=document.createElement("small");
    row.className="file-row";
    title.textContent=file.filename;
    note.textContent=(file.demo?"Demo · ":"")+"Expires "+new Date(expires*1000).toLocaleString();
    title.append(note);
    row.append(title,button("Open",()=>{
      remember(file.document_id); location.assign("/upload.html#resume");
    }),button("Delete",async()=>{
      if(!confirm("Delete this document and its analysis?")) return;
      try {await request("/documents/"+file.document_id,{method:"DELETE"});await load();}
      catch(e){message(e);}
    }));
    el("files").append(row);
  }
}
el("switch").onclick=()=>{
  if(["link","attach"].includes(mode)) location.replace("/account.html");
  else show(mode==="login"?"signup":"login");
};
el("forgot").onclick=()=>show("forgot");
el("add-email").onclick=()=>show("attach");
form.onsubmit=async event=>{
  event.preventDefault();
  const data=Object.fromEntries(new FormData(form));
  if(data.confirm!==undefined && data.confirm!==data.password){
    el("notice").textContent="Passwords do not match.";
    return;
  }
  delete data.confirm;
  for(const button of form.querySelectorAll("button")) button.disabled=true;
  el("notice").textContent="";
  try{
    const send={signup:"request-verification",forgot:"forgot-password",attach:"request-link"}[mode];
    if(send){
      const result=await api(send,"POST",data);
      el("intro").textContent="If this address is eligible, use the latest link. "+
        (result.local_preview?"Local mode saves the link in uploads/mail-preview on the server. No email was sent.":
        "Check your inbox and spam folder.");
      el("submit").textContent="Resend link";
      return;
    }
    if(mode==="reset" || mode==="link"){
      await api(mode==="reset"?"reset-password":"verify-email","POST",{...data,token:match[2]});
      if(mode==="link"){location.replace("/account.html");return;}
      remember(null);
      notifyLogout();
      show("login");
      el("intro").textContent="Password updated. Sign in with your new password.";
      return;
    }
    if(mode==="verify") data.token=match[2];
    await api(mode==="verify"?"register":"login","POST",data);
    form.reset(); remember(null);
    const demo=location.hash.match(/^#upload(#demo-(?:scholarship|internship|welfare))?$/);
    if(demo) location.replace("/upload.html"+(demo[1]||""));
    else location.replace("/account.html");
  }catch(e){
    if(mode==="login" && e.code==="LOGIN_LOCKED"){
      show("login");
      el("heading").textContent="Sign-in paused";
      el("intro").textContent="Too many failed attempts. Try again after "+
        new Date(Date.now()+1000*e.retryAfter).toLocaleTimeString()+
        " or select Forgot password to reset your password now. Two-factor authentication stays on if enabled.";
      form.elements.username.value=data.username;
    }else if(mode==="login" && ["SECOND_FACTOR","INVALID_CODE"].includes(e.code)){
      const input=form.elements.code;
      input.disabled=false;
      input.parentElement.hidden=false;
      input.value="";
      input.focus();
      el("submit").textContent="Verify and sign in";
      el("intro").textContent=e.message;
      el("notice").textContent="";
    }else if(mode==="link" && e.status===401) el("notice").textContent="Sign in first, then reopen your verification link.";
    else message(e);
  }finally{for(const button of form.querySelectorAll("button")) button.disabled=false;}
};
el("logout").onclick=async()=>{
  try{await api("logout","POST");leave();}catch(e){message(e);}
};
el("close-account").onsubmit=async event=>{
  event.preventDefault();
  if(!confirm("Delete your account permanently?")) return;
  try{await api("me","DELETE",Object.fromEntries(new FormData(event.target)));leave();}
  catch(e){message(e);}
};
if(match) show(match[1]);
else try{await load();}catch(e){if(e.status===401) show("login");else message(e);}
