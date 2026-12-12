const $=s=>document.querySelector(s);
const API=(window.API_BASE||"").replace(/\/$/,"");
const S={st:null,mat:null,topics:[],qi:0,cur:null,hist:[],stream:null};
const el=(t,x,c)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;if(c)e.className=c;return e};
const lang=()=>$("#lang").value;
function toast(m){const t=$("#toast");t.textContent=m;t.classList.add("on");setTimeout(()=>t.classList.remove("on"),3500)}
async function api(p,o={}){
  const json=o.body&&!(o.body instanceof FormData);
  const r=await fetch(API+p,{method:o.method||"GET",headers:{...(json?{"Content-Type":"application/json"}:{}),...(o.headers||{})},body:json?JSON.stringify(o.body):o.body});
  if(!r.ok){let m="Something went wrong";try{m=(await r.json()).detail||m}catch{}throw new Error(m)}
  return r.json();
}
async function run(btn,fn){btn.disabled=true;try{await fn()}catch(e){toast(e.message)}btn.disabled=false}

// ---- login ----
function enter(st){
  S.st=st;try{localStorage.setItem("sa_st",JSON.stringify(st))}catch{}
  $("#login").hidden=true;$("#app").hidden=false;$("#who").hidden=$("#out").hidden=false;
  $("#who").textContent=st.name+" · "+st.cls;attStatus();
}
$("#lg").onclick=function(){run(this,async()=>{
  const b={name:$("#ln").value,cls:$("#lc").value,email:$("#le").value,phone:$("#lp").value};
  if(!b.name||!b.cls||!b.email||!b.phone)throw new Error("Please fill all four fields");
  enter(await api("/api/login",{method:"POST",body:b}));
})};
$("#demo").onclick=()=>{$("#ln").value="Demo Student";$("#lc").value="Class 10";$("#le").value="demo.student@gmail.com";$("#lp").value="9876543210"};
$("#out").onclick=()=>{try{localStorage.removeItem("sa_st")}catch{}location.reload()};
try{const s=JSON.parse(localStorage.getItem("sa_st")||"null");if(s)enter(s)}catch{}

// ---- tabs ----
document.querySelectorAll(".tabs button").forEach(b=>b.onclick=()=>{
  document.querySelectorAll(".tabs button").forEach(x=>x.classList.toggle("on",x===b));
  document.querySelectorAll(".tab").forEach(t=>t.hidden=t.id!=="t-"+b.dataset.t);
  if(b.dataset.t==="weak")weak();if(b.dataset.t==="att")attStatus();
});

// ---- learn ----
$("#file").onchange=async e=>{
  const f=e.target.files[0];if(!f)return;const fd=new FormData();fd.append("file",f);
  try{toast("Reading file…");$("#mat").value=(await api("/api/upload",{method:"POST",body:fd})).text;toast("File loaded")}catch(x){toast(x.message)}
};
$("#build").onclick=function(){run(this,async()=>{
  const text=$("#mat").value.trim();if(text.length<80)throw new Error("Add a bit more material first");
  toast("Reading your material…");
  const r=await api("/api/material",{method:"POST",body:{student_id:S.st.id,text,lang:lang()}});
  S.mat=r.id;S.topics=r.topics;S.qi=0;
  const box=$("#topics");box.textContent="";
  r.topics.forEach((t,i)=>{const c=el("span",t.name,"chip");c.title=t.summary;c.style.animationDelay=i*70+"ms";box.append(c)});
  $("#practice").hidden=$("#askbox").hidden=$("#delmat").hidden=false;
})};
$("#delmat").onclick=function(){run(this,async()=>{
  await api("/api/material/"+S.mat,{method:"DELETE"});S.mat=null;S.topics=[];
  $("#mat").value=$("#topics").textContent=$("#qa").textContent=$("#aa").textContent="";
  $("#practice").hidden=$("#askbox").hidden=$("#delmat").hidden=true;toast("Material deleted");
})};
async function newQ(btn,weak){await run(btn,async()=>{
  $("#qa").textContent="Thinking up a question…";
  const r=await api("/api/question",{method:"POST",body:{material_id:S.mat,student_id:S.st.id,weak,qi:S.qi++,lang:lang()}});
  S.cur=r;const b=$("#qa");b.textContent="";
  const ta=el("textarea");ta.placeholder="Type your answer in your own words";
  const sb=el("button","Submit answer"),fb=el("div");
  sb.onclick=()=>run(sb,async()=>{
    if(!ta.value.trim())throw new Error("Write an answer first");
    const m=await api("/api/mark",{method:"POST",body:{material_id:S.mat,student_id:S.st.id,topic:r.topic,question:r.question,answer:ta.value,lang:lang()}});
    fb.textContent="";const res=el("div",null,"res"),ring=el("div",null,"ring");ring.style.setProperty("--p",m.score*10);ring.append(el("span",m.score+"/10"));
    const txt=el("div");txt.append(el("div","✔ "+m.right),el("div","✘ Missing: "+m.missing));
    res.append(ring,txt);fb.append(res,el("blockquote","From your material"+(m.page?" (page "+m.page+")":"")+": “"+m.quote+"”"));
  });
  b.append(el("span",r.kind+" · "+r.topic,"tag"),el("div",r.question,"q"),ta,sb,fb);
})}
$("#nq").onclick=function(){newQ(this,false)};$("#wq").onclick=function(){newQ(this,true)};
$("#ab").onclick=function(){run(this,async()=>{
  const q=$("#aq").value.trim();if(!q)return;
  const r=await api("/api/ask",{method:"POST",body:{material_id:S.mat,question:q,lang:lang()}});
  const b=$("#aa");b.textContent="";b.append(el("div",r.answer));
  if(r.covered&&r.quote)b.append(el("blockquote","From your material"+(r.page?" (page "+r.page+")":"")+": “"+r.quote+"”"));
  if(!r.covered)b.append(el("span","Not covered in your material","tag"));
})};

// ---- weak topics ----
async function weak(){
  const b=$("#wk");if(!S.mat){b.textContent="Build topics first.";return}
  const rows=await api(`/api/weak?material_id=${S.mat}&student_id=${S.st.id}`);b.textContent="";
  rows.forEach(r=>{
    b.append(el("div",r.topic+(r.avg==null?" · not tried yet":" · avg "+r.avg+"/10 ("+r.n+" answered)"),"mut"));
    const bar=el("div",null,"bar"),i=el("i");i.style.width=(r.avg==null?0:r.avg*10)+"%";
    i.style.background=r.avg==null?"transparent":r.avg>=7?"var(--ok)":"var(--bad)";bar.append(i);b.append(bar);
  });
}

// ---- doubt chat ----
function bub(t,c){const d=el("div",t,"bub "+c);$("#chat").append(d);$("#chat").scrollTop=1e9}
$("#cs").onclick=function(){run(this,async()=>{
  const q=$("#ci").value.trim();if(!q)return;$("#ci").value="";bub(q,"me");S.hist.push({role:"student",content:q});
  try{const r=await api("/api/chat",{method:"POST",body:{student_id:S.st.id,material_id:S.mat,history:S.hist,lang:lang()}});S.hist.push({role:"tutor",content:r.reply});bub(r.reply,"bot")}
  catch(e){S.hist.pop();throw e}
})};
$("#ci").onkeydown=e=>{if(e.key==="Enter")$("#cs").click()};

// ---- attendance ----
function showAtt(a){$("#astat").textContent=(a.today?"✅ Present today":"⏳ Not marked today")+" · 🔥 "+a.streak+" day streak · "+a.days.length+" days total"}
async function attStatus(){try{showAtt(await api("/api/attendance?student_id="+S.st.id))}catch{}}
$("#camon").onclick=async()=>{try{
  S.stream=await navigator.mediaDevices.getUserMedia({video:true});const v=$("#cam");v.srcObject=S.stream;v.hidden=false;await v.play();$("#scan").hidden=false;
}catch{toast("Camera not available. Use manual marking.")}};
function camOff(){if(S.stream)S.stream.getTracks().forEach(t=>t.stop());S.stream=null;$("#cam").hidden=$("#scan").hidden=true}
$("#scan").onclick=function(){run(this,async()=>{
  const v=$("#cam"),c=document.createElement("canvas");c.width=v.videoWidth;c.height=v.videoHeight;c.getContext("2d").drawImage(v,0,0);
  showAtt(await api("/api/attendance",{method:"POST",body:{student_id:S.st.id,method:"face",image:c.toDataURL("image/jpeg",.8)}}));camOff();toast("Face verified. Marked present!");
})};
$("#manual").onclick=function(){run(this,async()=>{showAtt(await api("/api/attendance",{method:"POST",body:{student_id:S.st.id,method:"manual"}}));camOff()})};

// ---- teacher ----
$("#tgo").onclick=function(){run(this,async()=>{
  const k=$("#tk").value,rows=await api("/api/teacher/students",{headers:{"x-teacher-key":k}});
  const t=$("#tt");t.textContent="";const cols=["name","cls","email","phone","days_present","answers","avg_score","doubts"];
  const hr=el("tr");cols.forEach(c=>hr.append(el("th",c.replace("_"," "))));t.append(hr);
  rows.forEach(r=>{const tr=el("tr");cols.forEach(c=>tr.append(el("td",r[c]==null?"–":r[c])));t.append(tr)});
  const a=$("#csv");a.href=API+"/api/teacher/export.csv?key="+encodeURIComponent(k);a.hidden=false;
})};
