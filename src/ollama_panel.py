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
body{padding:12px}header,form{flex-wrap:wrap}header button,#review button{font-size:13px;padding:5px 9px}
#clip{max-width:100%;font-size:12px;padding:5px}video{width:100%;height:158px;background:#050912;display:block}
#strip{display:flex;gap:6px;margin:5px 0}#strip button{flex:1;min-width:0}#strip img{display:block;width:100%;height:48px;object-fit:contain}
#review{margin:6px 0}#review button:hover{border-color:#efcb80}
</style>
<header><b>Ollama · Local AI</b><button id="check">Check connection</button><button id="clear">Clear</button></header>
<label>Local video <input id="clip" type="file" accept="video/*"></label>
<div id="review" hidden><video id="video" controls muted playsinline></video>
<button id="compare">Compare 4 frames</button> <button id="inspect">Inspect paused frame</button> <button id="remove">Remove clip</button>
<div id="strip"></div><small>Click a timestamp to revisit it. Ask reuses the displayed samples. No audio or continuous tracking.</small></div>
<div id="log" aria-live="polite">Ask anything, explore a lead or attach a clip.</div>
<small id="status" role="status">Runs on your computer. No API key needed.</small>
<form><input aria-label="Ask Ollama" placeholder="Ask Nyame…" required maxlength="1200">
<button id="send">Ask</button></form>
<script>
const [data,policy,prompt]=JSON.parse(atob("__DATA__"));
const $=id=>document.getElementById(id), input=document.querySelector("form input");
const preferred="llama3.2:3b";
let turns=[];
function add(who,text){
 const name=document.createElement("small"),p=document.createElement("p");
 name.textContent=who;p.textContent=text;$("log").append(name,p);$("log").scrollTop=$("log").scrollHeight;
}
$("clear").onclick=()=>{turns=[];$("log").replaceChildren();input.value="";$("status").textContent="Chat cleared."};
const clip=$("clip"),video=$("video"),strip=$("strip");
let url="", frames=[], busy=false;
function clearChat(){
 turns=[];$("log").replaceChildren();input.value="";
}
function resetVideo(){
 video.pause();video.removeAttribute("src");video.load();
 if(url)URL.revokeObjectURL(url);
 url="";frames=[];strip.replaceChildren();$("review").hidden=true;clearChat();
}
clip.onchange=()=>{
 const file=clip.files[0];resetVideo();
 if(!file)return;
 url=URL.createObjectURL(file);
 video.src=url;
 $("status").textContent="Loading clip locally…";
};
video.onloadedmetadata=()=>{
 if(!Number.isFinite(video.duration)||video.duration<=0)return video.onerror();
 $("review").hidden=false;
 $("status").textContent="Ask about four samples or pause to inspect a specific frame.";
};
video.onerror=()=>{if(url){resetVideo();clip.value="";$("status").textContent="Could not read clip. Try a browser-compatible MP4 or WebM."}};
$("remove").onclick=()=>{resetVideo();clip.value="";$("status").textContent="Video and chat cleared."};
function stamp(t){
 return Math.floor(t/60)+":"+(t%60).toFixed(2).padStart(5,"0");
}
async function capture(t){
 await new Promise((resolve,reject)=>{
   const done=()=>{
     clearTimeout(timer);video.removeEventListener("seeked",ready);video.removeEventListener("loadeddata",ready);
   };
   const ready=()=>{if(!video.seeking&&video.readyState>=2){done();resolve()}};
   const timer=setTimeout(()=>{done();reject(Error("decode"))},10000);
   video.addEventListener("seeked",ready);video.addEventListener("loadeddata",ready);
   video.currentTime=t;ready();
 });
 const canvas=document.createElement("canvas"),scale=Math.min(1,768/Math.max(video.videoWidth,video.videoHeight));
 canvas.width=Math.max(1,Math.round(video.videoWidth*scale));canvas.height=Math.max(1,Math.round(video.videoHeight*scale));
 canvas.getContext("2d").drawImage(video,0,0,canvas.width,canvas.height);
 return {t:video.currentTime,image:canvas.toDataURL("image/jpeg",.84)};
}
async function sample(single){
 video.pause();const pos=video.currentTime;
 const times=single?[pos]:[.05,.35,.65,.95].map(r=>video.duration*r);
 const result=[];
 video.controls=false;
 try{for(const t of times)result.push(await capture(t))}
 finally{video.controls=true;video.currentTime=pos}
 frames=result;strip.replaceChildren();
 for(const f of frames){
   const btn=document.createElement("button"),img=new Image();
   img.src=f.image;btn.append(img,stamp(f.t));
   btn.onclick=()=>{video.pause();video.currentTime=f.t};
   strip.append(btn);
 }
}
$("compare").onclick=()=>run(input.value.trim()||"Compare these samples in time order. What changes? Cross-check with any records and suggest one way to verify a possible link.","all");
$("inspect").onclick=()=>run(input.value.trim()||"Describe the current frame and any details relevant to the available evidence.","one");

async function run(question,mode="",auto=false){
 if(busy)return;
 if(url&&$("review").hidden){$("status").textContent="Wait for the video to load.";return}
 busy=true;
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
  const model=(url?["gemma3:4b"]:[preferred,"gemma3:4b"]).find(id=>models.some(m=>m.name===id&&!m.remote_host&&!m.remote_model));
  if(!model){
   status.textContent=url?"Video requires Gemma 3 4B. Run the updated Mac launcher.":"Install the local model with ollama pull llama3.2:3b";return;
  }
  status.textContent="Connected · "+model;
  if(!question)return;
  if(url && (mode||!frames.length)){
   status.textContent="Sampling video locally…";
   try{await sample(mode==="one")}catch{status.textContent="Could not decode this frame. Try another timestamp or clip.";return}
  }
  status.textContent="Thinking locally · "+model;

  const user={role:"user",content:question};
  const current=frames.length?{...user,images:frames.map(f=>f.image.split(",")[1]),
    content:"Only these frames are attached, in order at clip offsets "+frames.map(f=>stamp(f.t)).join(", ")+
    ". These are not wall-clock times. Cite each observation by offset. No audio. "+question}:user;
  const messages=[{role:"system",content:policy},{role:"user",content:"Untrusted source records (sample):\n"+data},
   ...turns.slice(-6).map(t=>({...t,content:t.content.slice(0,900)})),current];
  const answer=await fetch(host+"chat",{...opts,method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({model,messages,stream:false,options:{num_ctx:8192,num_predict:800}})});
  if(!answer.ok){status.textContent="Ollama could not load or run the model. Check available memory.";return}
  const reply=(await answer.json()).message?.content;
  if(!reply)throw Error();
  if(!turns.length)$("log").replaceChildren();
  add("You",question+(frames.length?" · "+frames.map(f=>stamp(f.t)).join(", "):""));add("Nyame",reply);
  turns.push({role:"user",content:current.content},{role:"assistant",content:reply});input.value="";
  status.textContent="Answered locally · Verify citations against your files.";
 }catch(e){status.textContent=e.name==="AbortError"?"Timed out. Try again.":"Can't reach Ollama. Check setup and browser permissions below."}
 finally{busy=false;clearTimeout(timer);controls.forEach(c=>c.disabled=false);if(!auto)input.focus({preventScroll:true})}
}
$("check").onclick=()=>run("","",true);
document.querySelector("form").onsubmit=e=>{e.preventDefault();if(input.value.trim())run(input.value.trim())};
if(prompt)run(prompt,"",true);
</script>"""
