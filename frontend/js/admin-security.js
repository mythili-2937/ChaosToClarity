import {request as api} from './api.js';
let key='';
const request=path=>api(path,{headers:{Authorization:'Bearer '+key}});
document.getElementById('admin-login').onsubmit=e=>{e.preventDefault();key=document.getElementById('admin-key').value;document.getElementById('admin-key').value='';document.getElementById('panel').hidden=false;refresh();};
const el=id=>document.getElementById(id);
let events=[],busy=false;
async function refresh(){
  if(busy || document.hidden || el('panel').hidden)return;
  busy=true;
  try{
    const d=await request('/admin/security?search='+encodeURIComponent(el('security-search').value));
    events=d.events;
    el('security-status').textContent='Live · '+new Date().toLocaleTimeString();
    el('security-totals').textContent=`${d.documents} documents · ${d.sessions} guest sessions · ${d.total} audit entries · ${events.filter(e=>e.severity==='high').length} high severity in view`;
    const table=document.createElement('table');
    for(const values of [['Time','Severity','Event','Actor','Device','Network'],...events.map(e=>[new Date(e.stamp).toLocaleString(),e.severity,e.kind,e.actor,e.device,e.network])]){
      const tr=table.insertRow();for(const v of values){const td=tr.insertCell();td.textContent=v;}
    }
    el('security-feed').replaceChildren(table);
  }catch(e){if(e.status===401){key='';el('panel').hidden=true;alert('Administrator key rejected');}events=[];el('security-feed').replaceChildren();el('security-totals').textContent='';el('security-status').textContent=e.message;}
  finally{busy=false;}
}
el('verify-chain').onclick=async()=>{try{const d=await request('/admin/security/integrity');el('chain-status').textContent=d.valid?`Integrity verified: ${d.checked} entries`:`WARNING: audit integrity failed after ${d.checked} entries`;}catch(e){el('chain-status').textContent=e.message;}};
el('export-chain').onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(events,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='security-events.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
el('security-search').onchange=refresh;
setInterval(refresh,5000);
