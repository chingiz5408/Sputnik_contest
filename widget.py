from __future__ import annotations

import json
import zlib


WIDGET_HTML = """<!DOCTYPE html>
<html lang="uz">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  background:var(--tg-theme-bg-color,#ffffff);
  color:var(--tg-theme-text-color,#1c1c1e);
  padding:14px;
  font-size:14px;
  line-height:1.4;
}
.hdr{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}
.title{font-size:16px;font-weight:700}
.badge{
  font-size:11px;font-weight:600;padding:3px 8px;border-radius:99px;
  background:rgba(42,171,238,.14);color:var(--tg-theme-button-color,#2aabee)
}
.badge.ok{background:rgba(52,199,89,.16);color:#24a148}
.field{margin-bottom:10px}
label{
  display:block;font-size:12px;font-weight:600;margin-bottom:4px;
  color:var(--tg-theme-hint-color,#6c757d)
}
input{
  width:100%;padding:9px 11px;border-radius:10px;font-size:14px;outline:none;
  border:1.5px solid rgba(128,128,128,.25);
  background:var(--tg-theme-secondary-bg-color,#f4f5f7);
  color:var(--tg-theme-text-color,#1c1c1e);
  transition:border-color .15s
}
input:focus{border-color:var(--tg-theme-button-color,#2aabee)}
.row{display:flex;gap:8px;margin-top:12px}
button{
  flex:1;padding:10px 12px;border:none;border-radius:10px;
  font-size:14px;font-weight:600;cursor:pointer;transition:opacity .15s
}
button:disabled{opacity:.55;cursor:not-allowed}
.btn-p{
  background:var(--tg-theme-button-color,#2aabee);
  color:var(--tg-theme-button-text-color,#ffffff)
}
.btn-d{
  background:rgba(255,59,48,.13);
  color:var(--tg-theme-destructive-text-color,#ff3b30)
}
.btn-s{
  background:var(--tg-theme-secondary-bg-color,#eceef1);
  color:var(--tg-theme-text-color,#1c1c1e)
}
.card{
  background:var(--tg-theme-secondary-bg-color,#f4f5f7);
  border-radius:12px;padding:11px 12px;margin-bottom:10px
}
.kv{margin-bottom:6px}
.kv:last-child{margin-bottom:0}
.k{font-size:11px;color:var(--tg-theme-hint-color,#6c757d)}
.v{font-size:14px;font-weight:600;word-break:break-word}
.msg{margin-top:9px;font-size:12px;min-height:16px}
.msg.err{color:var(--tg-theme-destructive-text-color,#ff3b30)}
.msg.ok{color:#24a148}
.hide{display:none}
</style>
</head>
<body>
<div class="hdr">
  <div class="title" id="t">🏆 Contest</div>
  <span class="badge" id="b">Ro'yxatdan o'tish</span>
</div>

<div id="v-form">
  <div class="field">
    <label for="fn">👤 Ism va familiya</label>
    <input id="fn" type="text" maxlength="80" placeholder="Masalan: Ali Valiyev" autocomplete="off">
  </div>
  <div class="field">
    <label for="sc">💻 SamCoding akkaunt</label>
    <input id="sc" type="text" maxlength="64" placeholder="Masalan: ali_coder" autocomplete="off">
  </div>
  <div class="row">
    <button class="btn-p" id="sub">🚀 Ro'yxatdan o'tish</button>
    <button class="btn-s hide" id="can">Bekor</button>
  </div>
</div>

<div id="v-done" class="hide">
  <div class="card">
    <div class="kv"><div class="k">👤 Ism va familiya</div><div class="v" id="d-fn"></div></div>
    <div class="kv"><div class="k">💻 SamCoding akkaunt</div><div class="v" id="d-sc"></div></div>
  </div>
  <div class="row">
    <button class="btn-p" id="ed">✏️ Tahrirlash</button>
    <button class="btn-d" id="dl">🗑 Chiqish</button>
  </div>
</div>

<div class="msg" id="m"></div>

<script>
const $=id=>document.getElementById(id);
let st={title:"Sputnik Academy Contest",full_name:"",samcoding:"",registered:false};
let editing=false,busy=false;

function parseData(raw){
  if(!raw)return;
  try{
    const o=typeof raw==="string"?JSON.parse(raw):raw;
    if(o&&typeof o==="object")st=Object.assign({},st,o);
  }catch(_){}
}

function setMsg(txt,cls){
  const el=$("m");
  el.textContent=txt||"";
  el.className="msg"+(cls?" "+cls:"");
}

function render(){
  $("t").textContent="🏆 "+(st.title||"Contest");
  const showDone=st.registered&&!editing;
  $("v-form").className=showDone?"hide":"";
  $("v-done").className=showDone?"":"hide";
  $("b").textContent=st.registered?"Tasdiqlangan":"Ro'yxatdan o'tish";
  $("b").className="badge"+(st.registered?" ok":"");
  if(showDone){
    $("d-fn").textContent=st.full_name;
    $("d-sc").textContent=st.samcoding;
  }else{
    $("fn").value=st.full_name||"";
    $("sc").value=st.samcoding||"";
    $("sub").textContent=st.registered?"💾 Saqlash":"🚀 Ro'yxatdan o'tish";
    $("can").className=st.registered?"btn-s":"btn-s hide";
  }
}

function utf8Len(s){
  let n=0;
  for(let i=0;i<s.length;i++){
    const c=s.charCodeAt(i);
    if(c<0x80)n+=1;
    else if(c<0x800)n+=2;
    else if(c>=0xD800&&c<=0xDBFF){n+=4;i++;}
    else n+=3;
  }
  return n;
}

function splitUtf8(str,maxBytes){
  const out=[];let cur="",len=0;
  for(const ch of str){
    const cl=utf8Len(ch);
    if(len+cl>maxBytes&&cur){out.push(cur);cur=ch;len=cl;}
    else{cur+=ch;len+=cl;}
  }
  if(cur)out.push(cur);
  return out;
}

async function sendReq(payload){
  if(typeof TelegramWidget==="undefined"||!TelegramWidget.request){
    throw new Error("TelegramWidget API topilmadi");
  }
  return await TelegramWidget.request(payload);
}

function parseRes(res){
  const raw=res&&(res.result!==undefined?res.result:res.data!==undefined?res.data:res);
  if(typeof raw==="string"){
    try{return JSON.parse(raw);}catch(_){return{ok:true,raw};}
  }
  return raw||{ok:true};
}

$("sub").onclick=async()=>{
  if(busy)return;
  const fn=$("fn").value.trim().replace(/\\s+/g," ");
  const sc=$("sc").value.trim();
  if(fn.split(" ").length<2||fn.length<3){
    setMsg("Ism va familiyangizni to'liq kiriting (kamida 2 so'z).","err");
    return;
  }
  if(sc.length<2||sc.includes(" ")){
    setMsg("SamCoding username'ini to'g'ri kiriting (bo'sh joysiz).","err");
    return;
  }
  const body=fn+"\\n"+sc;
  const chunks=splitUtf8(body,56);
  if(chunks.length>4){
    setMsg("Kiritilgan matn juda uzun, qisqaroq yozing.","err");
    return;
  }
  busy=true;$("sub").disabled=true;setMsg("Yuborilmoqda...","");
  try{
    let last=null;
    for(let i=0;i<chunks.length;i++){
      last=await sendReq("d"+(i+1)+"/"+chunks.length+":"+chunks[i]);
    }
    const r=parseRes(last);
    if(r&&r.ok===false){
      setMsg(r.error||"Xatolik yuz berdi.","err");
    }else{
      st.full_name=(r&&r.full_name)||fn;
      st.samcoding=(r&&r.samcoding)||sc;
      st.registered=true;
      editing=false;
      render();
      setMsg("✅ Muvaffaqiyatli saqlandi!","ok");
    }
  }catch(e){
    setMsg("Yuborishda xatolik: "+(e&&e.message?e.message:"qayta urining"),"err");
  }finally{
    busy=false;$("sub").disabled=false;
  }
};

$("ed").onclick=()=>{editing=true;setMsg("","");render();};
$("can").onclick=()=>{editing=false;setMsg("","");render();};

$("dl").onclick=async()=>{
  if(busy)return;
  busy=true;$("dl").disabled=true;setMsg("O'chirilmoqda...","");
  try{
    const r=parseRes(await sendReq("del"));
    if(r&&r.ok===false){
      setMsg(r.error||"O'chirishda xatolik.","err");
    }else{
      st.full_name="";st.samcoding="";st.registered=false;editing=false;
      render();
      setMsg("🗑 Ro'yxatdan chiqdingiz.","");
    }
  }catch(_){
    setMsg("Xatolik yuz berdi, qayta urining.","err");
  }finally{
    busy=false;$("dl").disabled=false;
  }
};

if(typeof TelegramWidget!=="undefined"){
  parseData(TelegramWidget.chatData);
  if(typeof TelegramWidget.onEvent==="function"){
    TelegramWidget.onEvent("chatDataChanged",()=>{
      parseData(TelegramWidget.chatData);
      render();
    });
  }
}
render();
</script>
</body>
</html>
"""


def build_widget_chat_data(
    contest_title: str,
    full_name: str = "",
    samcoding_account: str = "",
    registered: bool = False,
) -> str:
    return json.dumps(
        {
            "title": contest_title,
            "full_name": full_name,
            "samcoding": samcoding_account,
            "registered": registered,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )


def widget_compressed_size() -> int:
    return len(zlib.compress(WIDGET_HTML.encode("utf-8"), level=9))
