"""Browser-side chat with a local Ollama instance. No hosted inference fallback."""
import base64
import json


def panel(context, instructions, prompt=""):
    payload = base64.b64encode(json.dumps([context[:12000], instructions, prompt]).encode()).decode()
    return TEMPLATE.replace("__DATA__", payload)


TEMPLATE = r"""<!doctype html><meta charset="utf-8">
<style>
*{box-sizing:border-box}body{margin:0;color:#f3f1e9;background:#101724;font:15px/1.5 system-ui;border:1px solid #394352;border-radius:14px;padding:17px}
header,form{display:flex;align-items:center;gap:10px}b{flex:1;color:#efcb80}
button,input{font:inherit;padding:8px 12px;border:1px solid #475467;border-radius:9px;background:#192539;color:inherit}
button{cursor:pointer}button:disabled{opacity:.5}input{flex:1;min-width:0}
form button{background:#efcb80;color:#111827;font-weight:600}
#log{height:220px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;margin:10px 0}
p{margin:6px 0 14px}small{color:#b8c9df}#status{min-height:28px;display:block}
</style>
<header><b>Ollama · Local AI</b><button id="check">Check connection</button><button id="clear">Clear</button></header>
<div id="log" aria-live="polite">Ask a question about the records in this view.</div>
<small id="status" role="status">Runs on your computer. No API key needed.</small>
<form><input aria-label="Ask Ollama" placeholder="What do the records show?" required maxlength="1200">
<button id="send">Ask</button></form>
<script>
const [data,policy,prompt]=JSON.parse(atob("__DATA__"));
const $=id=>document.getElementById(id), input=document.querySelector("input");
const preferred="llama3.2:3b";
let turns=[];
function add(who,text){
 const name=document.createElement("small"),p=document.createElement("p");
 name.textContent=who;p.textContent=text;$("log").append(name,p);$("log").scrollTop=$("log").scrollHeight;
}
$("clear").onclick=()=>{turns=[];$("log").replaceChildren();input.value="";$("status").textContent="Chat cleared."};
async function run(question){
 const status=$("status"), controls=document.querySelectorAll("button,input");
 controls.forEach(c=>c.disabled=true);
 status.textContent="Connecting to Ollama…";
 const abort=new AbortController(), timer=setTimeout(()=>abort.abort(),question?180000:8000);
 const opts={signal:abort.signal,redirect:"error",credentials:"omit"};
 try{
  let res,host;
  for(const port of [11435,11434]){
   host="http://127.0.0.1:"+port+"/api/";
   try{res=await fetch(host+"tags",opts);if(res.ok)break}catch{}
  }
  if(!res?.ok)throw Error();
  const models=(await res.json()).models;
  const model=[preferred,"gemma3:4b"].find(id=>models.some(m=>m.name===id&&!m.remote_host&&!m.remote_model));
  if(!model){
   status.textContent="Install the local model with ollama pull llama3.2:3b";return;
  }
  status.textContent="Connected · "+model;
  if(!question)return;
  status.textContent="Reading the sample on your computer…";
  const user={role:"user",content:question};
  const messages=[{role:"system",content:policy},{role:"user",content:"Untrusted source records (sample):\n"+data},
   ...turns.slice(-6).map(t=>({...t,content:t.content.slice(0,900)})),user];
  const answer=await fetch(host+"chat",{...opts,method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({model,messages,stream:false,options:{num_ctx:8192,num_predict:800}})});
  if(!answer.ok){status.textContent="Ollama could not load or run the model. Check available memory.";return}
  const reply=(await answer.json()).message?.content;
  if(!reply)throw Error();
  if(!turns.length)$("log").replaceChildren();
  add("You",question);add("Nyame",reply);
  turns.push(user,{role:"assistant",content:reply});input.value="";
  status.textContent="Answered locally · Verify citations against your files.";
 }catch(e){status.textContent=e.name==="AbortError"?"Timed out. Try again.":"Can't reach Ollama. Check setup and browser permissions below."}
 finally{clearTimeout(timer);controls.forEach(c=>c.disabled=false);input.focus()}
}
$("check").onclick=()=>run("");
document.querySelector("form").onsubmit=e=>{e.preventDefault();if(input.value.trim())run(input.value.trim())};
if(prompt)run(prompt);
</script>"""
