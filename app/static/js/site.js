"use strict";
const $ = (selector, root=document) => root.querySelector(selector);
const main = $("#main");
const categories = {all:"Все", Games:"Игры", Movies:"Кино", Anime:"Аниме", Books:"Книги", Series:"Сериалы", Other:"Другое"};
const roleNames = {user:"Участник",creator:"Творец",moderator:"Модератор",admin:"Администратор"};
const esc = (v="") => String(v ?? "").replace(/[&<>"']/g, ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const safeImage = (v) => typeof v==="string" && /^\/(?:static\/images\/[a-z0-9-]+\.webp|uploads\/artworks\/[a-f0-9]{32}\.jpg)$/.test(v) ? v : "";
const safeSource = (v) => typeof v==="string" && /^https:\/\/(?:en\.wikipedia\.org\/wiki\/|store\.steampowered\.com\/app\/|www\.tvmaze\.com\/shows\/|www\.themoviedb\.org\/|myanimelist\.net\/anime\/|openlibrary\.org\/|www\.minecraft\.net\/|www\.roblox\.com\/|corp\.roblox\.com\/|www\.marvel\.com\/)/.test(v)?esc(v):"";
const num = (v) => Number.isFinite(Number(v))? Number(v):0;
const dateText = (v) => v ? new Date(v).toLocaleString("ru-RU",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"}) : "";
const avatar = (name) => '<span class="avatar">'+esc(String(name||"?").charAt(0).toUpperCase())+'</span>';
let user=null, catalog=[], screenVersion=0, refreshJob=null, toastTimer=null;
let stopChat=()=>{};
let tokens=JSON.parse(sessionStorage.getItem("fandom_session")||"null");

function saveTokens(t){
  tokens=t;
  if(t)sessionStorage.setItem("fandom_session",JSON.stringify(t));else sessionStorage.removeItem("fandom_session");
}
async function request(path, {method="GET",body,form=false,auth=true,retry=true}={}){
  const headers={};
  if(auth&&tokens)headers.Authorization="Bearer "+tokens.access_token;
  if(body!==undefined&&!form){headers["Content-Type"]="application/json";body=JSON.stringify(body);}
  let response=await fetch(path,{method,headers,body});
  if(response.status===401&&auth&&tokens&&retry&&path!=="/auth/refresh"){
    try {
      if(!refreshJob)refreshJob=request("/auth/refresh",{method:"POST",body:{refresh_token:tokens.refresh_token},auth:false,retry:false}).then(saveTokens).finally(()=>{refreshJob=null;});
      await refreshJob;
      return request(path,{method,body:form?body:body===undefined?undefined:JSON.parse(body),form,auth,retry:false});
    } catch(e){saveTokens(null);user=null;updateNav();throw Error("Сессия истекла. Войдите снова.");}
  }
  if(!response.ok){
    let data={};try{data=await response.json();}catch{}
    const detail=Array.isArray(data.detail)?data.detail.map(d=>d.msg).join("; "):data.detail;
    const error=Error(detail||"Ошибка запроса: "+response.status);error.status=response.status;throw error;
  }
  return response.status===204?null:response.json();
}
function toast(message,error=false){
  const el=$("#toast");el.hidden=false;el.textContent=message;el.classList.toggle("error",error);
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>{el.hidden=true;},4000);
}
function setMessage(el,message,error=false){
  if(!el)return;el.textContent=message;el.className="message "+(error?"error":"success");
}
function updateNav(){
  $("#account-nav").innerHTML=user?'<a href="/profile" class="quiet">'+avatar(user.username)+" "+esc(user.username)+'</a> <button id="logout" class="button secondary">Выйти</button>':'<a class="quiet" href="/login">Войти</a><a class="button primary" href="/register">Создать аккаунт</a>';
  const allowed=user&&["admin","moderator"].includes(user.role.name);
  $("#moderation-link").hidden=!allowed;
  if(user)$("#logout").onclick=async()=>{try{await request("/auth/logout",{method:"POST"});}catch{}saveTokens(null);user=null;updateNav();navigate("/");toast("Вы вышли из аккаунта");};
}
async function getUser(){
  if(tokens){try{user=await request("/auth/me");}catch{saveTokens(null);user=null;}}
  updateNav();
}
function navigate(path){
  history.pushState({}, "", path);render();window.scrollTo(0,0);
}
window.addEventListener("popstate",()=>render());
document.addEventListener("click",e=>{
  const a=e.target.closest("a[href]");if(!a||e.defaultPrevented||e.ctrlKey||e.metaKey||e.shiftKey||a.target||a.hasAttribute("download"))return;
  const url=new URL(a.href,location.href);
  if(url.origin===location.origin&&!url.pathname.startsWith("/docs")&&!url.pathname.startsWith("/uploads/")){
    e.preventDefault();navigate(url.pathname+url.search+url.hash);
  }
});
$("#global-search").addEventListener("submit",e=>{e.preventDefault();const q=new FormData(e.target).get("q").trim();navigate("/"+(q?"?q="+encodeURIComponent(q):""));});
function sideCommunities(){
  $("#side-communities").innerHTML=catalog.slice(0,5).map(f=>'<a class="side-fandom" href="/community/'+num(f.id)+'">'+(safeImage(f.image_path)?'<img src="'+safeImage(f.image_path)+'" alt="">':'<span class="mini-cover">'+esc(f.name.charAt(0))+'</span>')+esc(f.name)+'</a>').join("");
}
function markNav(category){
  document.querySelectorAll("[data-nav]").forEach(a=>a.classList.toggle("selected",a.dataset.nav===category));
}
function errorPage(error){
  main.innerHTML='<div class="error-box"><h3>Не удалось загрузить страницу</h3><p>'+esc(error.message)+'</p><button id="try-again">Повторить</button></div>';
  $("#try-again").onclick=render;
}
function empty(title,body){
  return '<div class="empty"><h3>'+esc(title)+'</h3><p>'+esc(body)+'</p></div>';
}
function cover(f){
  const src=safeImage(f.image_path);
  return '<div class="cover">'+(src?'<img class="cover-blur" src="'+src+'" alt="" aria-hidden="true" loading="lazy"><img class="cover-art" src="'+src+'" alt="'+esc(f.name)+' — обложка" loading="lazy" decoding="async">':'<span class="cover-letter">'+esc(f.name.charAt(0))+'</span>')+'<span class="category-chip">'+esc(categories[f.category]||f.category)+'</span></div>';
}
function card(f){
  return '<a class="fandom-card" href="/community/'+num(f.id)+'">'+cover(f)+'<div class="card-info"><h3>'+esc(f.name)+'<span class="arrow">↗</span></h3><p>'+esc(f.description||"Знакомьтесь с участниками и обсуждайте любимые истории.")+'</p><div class="card-bottom"><span><span class="dot"></span>'+num(f.joined_members)+' участников сайта</span><span class="view-link">Открыть →</span></div></div></a>';
}
async function home(version){
  const params=new URLSearchParams(location.search);
  const category=params.get("category")||"all",q=(params.get("q")||"").trim();
  markNav(category);
  $("#global-search input").value=q;
  const rows=await request("/fandoms/",{auth:false});
  if(version!==screenVersion)return;
  catalog=rows;sideCommunities();
  const filtered=rows.filter(f=>(category==="all"||f.category===category)&&(!q||(f.name+" "+(f.description||"")).toLowerCase().includes(q.toLowerCase())));
  const allCats=["all",...new Set([...Object.keys(categories).filter(k=>k!=="all"&&k!=="Other"),...rows.map(f=>f.category)])];
  main.innerHTML='<section class="hero"><div class="hero-copy"><div class="hero-kicker"><span class="pulse"></span> Твоя вселенная</div><h1>Найди тех, кто <span>на твоей волне.</span></h1><p>Любимые игры, фильмы и истории объединяют. Выбирай своё сообщество, обсуждай и делись творчеством.</p><div class="hero-actions"><button id="explore" class="button primary">Найти сообщество →</button>'+(!user?'<a href="/register" class="button outline">Присоединиться</a>':'<a href="/profile" class="button outline">Мой профиль</a>')+'</div></div></section><section id="catalog"><div class="section-heading"><div><h2>'+(q?"Результаты поиска": "Популярные сообщества")+'</h2><p>Открой для себя миры и людей с общими интересами.</p></div><span class="count">Найдено: '+filtered.length+'</span></div><div class="tabs">'+allCats.map(c=>'<a class="tab '+(c===category?"active":"")+'" href="/?'+new URLSearchParams({...c==="all"?{}:{category:c},...q?{q}:{}}).toString()+'">'+esc(categories[c]||c)+' <span class="tab-count">'+(c==="all"?rows.length:rows.filter(f=>f.category===c).length)+'</span></a>').join("")+'</div>'+(filtered.length?'<div class="card-grid">'+filtered.slice(0,24).map(card).join("")+'</div>'+(filtered.length>24?'<div class="load-more-row"><button id="load-more" class="button secondary">Показать ещё</button></div>':""):empty("Ничего не найдено","Попробуй другое название или категорию."))+'</section>';
  $("#explore").onclick=()=>$("#catalog").scrollIntoView({behavior:"smooth",block:"start"});
  let shown=24;
  const more=$("#load-more");
  if(more)more.onclick=()=>{
    $(".card-grid").insertAdjacentHTML("beforeend",filtered.slice(shown,shown+24).map(card).join(""));
    shown+=24;if(shown>=filtered.length)more.parentElement.hidden=true;
  };
}
function requireLogin(){
  if(!user){toast("Чтобы участвовать, войди в аккаунт.");navigate("/login");return false;}
  return true;
}
function bindForm(id,handler){
  const form=$(id);if(!form)return;
  form.onsubmit=async e=>{
    e.preventDefault();const submit=$('button[type=submit]',form);const message=$(".message",form);
    if(submit)submit.disabled=true;
    try{await handler(new FormData(form),form);}
    catch(err){if(message)setMessage(message,err.message,true);else toast(err.message,true);}
    finally{if(submit)submit.disabled=false;}
  };
}
function authPage(mode){
  markNav("");
  const reg=mode==="register",verify=mode==="verify";
  const hash=new URLSearchParams(location.hash.slice(1)),invite=hash.get("invite")==="1";
  if(verify){
    main.innerHTML='<div class="auth-layout"><a class="back" href="/">← На главную</a><section class="auth-card"><h1>Подтверждение почты</h1><p>Подтверди, что этот email принадлежит тебе.</p><form id="verify-form" class="form-stack">'+(invite?'<label class="field">Новый пароль<input type="password" name="password" minlength="15" maxlength="128" required autocomplete="new-password" placeholder="От 15 символов"></label>':'')+'<button class="button primary" type="submit">Подтвердить email</button><div class="message"></div></form><div class="auth-links"><a class="small-link" href="/login">Перейти ко входу</a></div></section></div>';
    bindForm("#verify-form",async(data,form)=>{
      const token=hash.get("token");if(!token)throw Error("Открой ссылку из письма.");
      const result=await request("/auth/verify",{method:"POST",auth:false,body:{token,...invite?{password:data.get("password")}:{}}});
      history.replaceState({},"","/verify");setMessage($(".message",form),result.message);$("button[type=submit]",form).hidden=true;
    });return;
  }
  main.innerHTML='<div class="auth-layout"><a class="back" href="/">← На главную</a><section class="auth-card"><h1>'+(reg?"Создай аккаунт":"С возвращением!")+'</h1><p>'+(reg?"Присоединяйся к сообществам Fandom. После регистрации подтверди настоящую почту по ссылке.":"Войди, чтобы общаться и делиться творчеством.")+'</p><form id="auth-form" class="form-stack"><label class="field">'+(reg?"Имя пользователя":"Логин или email")+'<input name="username" required '+(reg?'pattern="[A-Za-z0-9_]+" minlength="3" maxlength="50"':'maxlength="255"')+' autocomplete="username" placeholder="'+(reg?"your_nickname":"Ник или почта")+'"></label>'+(reg?'<label class="field">Email<input type="email" name="email" required maxlength="255" autocomplete="email" placeholder="name@example.com"></label>':'')+'<label class="field">Пароль<input type="password" name="password" required '+(reg?'minlength="15"':'')+' maxlength="128" autocomplete="'+(reg?"new-password":"current-password")+'" placeholder="'+(reg?"От 15 символов":"Введи пароль")+'"></label>'+(reg?'<label class="field">Повтори пароль<input type="password" name="repeat" required minlength="15" maxlength="128" autocomplete="new-password"></label>':'')+'<button type="submit" class="button primary">'+(reg?"Зарегистрироваться":"Войти")+'</button><div class="message"></div></form><div class="auth-links">'+(reg?'Уже есть аккаунт? <a class="small-link" href="/login">Войти</a>':'<a class="small-link" href="/register">Создать аккаунт</a><button id="resend" class="button secondary">Отправить письмо ещё раз</button>')+'</div></section></div>';
  bindForm("#auth-form",async(data,form)=>{
    if(reg){
      if(data.get("password")!==data.get("repeat"))throw Error("Пароли не совпадают");
      await request("/auth/register",{method:"POST",auth:false,body:{username:data.get("username"),email:data.get("email"),password:data.get("password")}});
      form.reset();setMessage($(".message",form),"Письмо отправлено. Проверь почту, включая папку «Спам», и перейди по ссылке.");
    }else{
      saveTokens(await request("/auth/login",{method:"POST",auth:false,form:true,body:new URLSearchParams({username:data.get("username"),password:data.get("password")})}));
      await getUser();if(!user)throw Error("Не удалось получить профиль");
      navigate("/");toast("Привет, "+user.username+"!");
    }
  });
  if(!reg)$("#resend").onclick=async()=>{
    const form=$("#auth-form");if(!form.reportValidity())return;
    const data=new FormData(form);
    try{const result=await request("/auth/resend",{method:"POST",auth:false,body:{username:data.get("username"),password:data.get("password")}});setMessage($(".message",form),result.message);}
    catch(e){setMessage($(".message",form),e.message,true);}
  };
}
function creatorStatus(account){
  if(account.role.name!=="user")return "";
  if(account.role_manually_set)return "Роль установлена администратором. Автоповышение отключено.";
  return "Роль творца будет доступна: "+dateText(account.creator_available_at)+" (через 24 часа с регистрации).";
}
function profile(){
  markNav("");
  if(!user){main.innerHTML='<div class="auth-layout"><div class="auth-card"><h1>Твой профиль</h1><p>Войди, чтобы увидеть аккаунт.</p><a class="button primary" href="/login">Войти</a></div></div>';return;}
  main.innerHTML='<a class="back" href="/">← На главную</a><section class="profile-card"><div class="profile-head">'+avatar(user.username)+'<div><h1>'+esc(user.username)+'</h1><span class="role-label">'+esc(roleNames[user.role.name]||user.role.name)+'</span></div></div><div class="profile-item"><span>Email</span><strong>'+esc(user.email)+'</strong></div><div class="profile-item"><span>Подтверждение почты</span><strong>'+(user.email_verified?"✓ Подтверждён":"Не подтверждён")+'</strong></div><div class="profile-item"><span>ID аккаунта</span><strong>'+num(user.id)+'</strong></div><div class="profile-item"><span>Роль</span><strong>'+esc(roleNames[user.role.name])+'</strong></div>'+(creatorStatus(user)?'<p class="message">'+esc(creatorStatus(user))+'</p>':"")+'<div class="form-actions"><a href="/" class="button primary">К сообществам →</a></div></section>';
}
async function community(id,version){
  markNav("");
  const f=await request("/fandoms/"+id,{auth:false});if(version!==screenVersion)return;
  let joined=false;
  if(user)joined=(await request("/fandoms/"+id+"/membership")).joined;
  if(version!==screenVersion)return;
  const src=safeImage(f.image_path);
  main.innerHTML='<a class="back" href="/">← Все сообщества</a><section class="community-banner">'+(src?'<img src="'+src+'" alt="">':'')+'<div class="banner-info"><span class="role-label">'+esc(categories[f.category]||f.category)+'</span><h1 style="margin-top:12px">'+esc(f.name)+'</h1><p>'+esc(f.description||"Сообщество Fandom")+'</p><button id="join" class="button '+(joined?"secondary":"primary")+'">'+(joined?"✓ Участник · Покинуть":"＋ Вступить")+'</button></div></section><div class="tabs" id="community-tabs"><button class="tab active" data-tab="threads">Обсуждения</button><button class="tab" data-tab="chat">Чат</button><button class="tab" data-tab="artworks">Арты</button></div><div class="community-grid"><section id="community-content" class="stack"></section><aside class="panel"><h3>О сообществе</h3><p>'+esc(f.description||"Здесь можно общаться, обсуждать и делиться творчеством.")+'</p><div class="profile-item" style="margin-top:13px"><span>Участники сайта</span><strong id="member-count">'+num(f.joined_members)+'</strong></div><div class="profile-item"><span>Категория</span><strong>'+esc(categories[f.category]||f.category)+'</strong></div><p>Будь уважителен к другим участникам. Публикуй только разрешённое творчество.</p>'+(safeSource(f.image_source)?'<a class="image-credit" target="_blank" rel="noopener noreferrer" href="'+safeSource(f.image_source)+'">Источник обложки ↗</a>':"")+'</aside></div>';
  $("#join").onclick=async()=>{if(!requireLogin())return;const button=$("#join");button.disabled=true;try{joined=(await request("/fandoms/"+id+"/join",{method:joined?"DELETE":"POST"})).joined;button.textContent=joined?"✓ Участник · Покинуть":"＋ Вступить";button.className="button "+(joined?"secondary":"primary");$("#member-count").textContent=(await request("/fandoms/"+id,{auth:false})).joined_members;toast(joined?"Ты вступил в сообщество":"Ты покинул сообщество");}catch(e){toast(e.message,true);}finally{button.disabled=false;}};
  let tabVersion=0;
  async function show(tab){
    stopChat();
    const myTab=++tabVersion;
    document.querySelectorAll("[data-tab]").forEach(el=>el.classList.toggle("active",el.dataset.tab===tab));
    const area=$("#community-content");if(!area)return;area.innerHTML='<div class="loading">Загрузка…</div>';
    const valid=()=>version===screenVersion&&myTab===tabVersion;
    try{
      if(tab==="threads")await threadPage(id,area,valid);
      if(tab==="chat")await chatPage(id,area,valid);
      if(tab==="artworks")await artPage(id,area,valid);
    }catch(e){if(valid())area.innerHTML=empty("Ошибка загрузки",e.message);}
  }
  $("#community-tabs").onclick=e=>{const b=e.target.closest("[data-tab]");if(b)show(b.dataset.tab);};
  await show("threads");
}
const likeButton=(kind,x)=>'<button class="action '+(x.liked?"liked":"")+'" data-like="'+kind+'" data-id="'+num(x.id)+'" data-liked="'+Boolean(x.liked)+'" aria-pressed="'+Boolean(x.liked)+'">♥ '+num(x.likes)+'</button>';
const reportButton=(kind,x)=>user&&num(x.author_id)!==num(user.id)?'<button class="action" data-report="'+kind+'" data-id="'+num(x.id)+'">⚑ Жалоба</button>':"";
function bindSocial(area){
  area.querySelectorAll("[data-like]").forEach(b=>{b.onclick=async()=>{
    if(!requireLogin())return;b.disabled=true;
    try{const r=await request("/likes/"+b.dataset.like+"/"+b.dataset.id,{method:b.dataset.liked==="true"?"DELETE":"POST"});b.dataset.liked=String(r.liked);b.classList.toggle("liked",r.liked);b.setAttribute("aria-pressed",String(r.liked));b.textContent="♥ "+r.likes;}catch(e){toast(e.message,true);}finally{b.disabled=false;}
  };});
  area.querySelectorAll("[data-report]").forEach(b=>{b.onclick=async()=>{
    if(!requireLogin())return;
    const reason=prompt("Укажи причину жалобы:");if(!reason||!reason.trim())return;
    try{await request("/reports/",{method:"POST",body:{kind:b.dataset.report,target_id:num(b.dataset.id),reason:reason.trim()}});toast("Жалоба отправлена модератору");}catch(e){toast(e.message,true);}
  };});
}
async function threadPage(id,area,valid){
  const rows=await request("/fandoms/"+id+"/threads");if(!valid())return;
  area.innerHTML=(user?'<section class="panel"><h3>Создать обсуждение</h3><form id="thread-form" class="form-stack"><input name="title" required maxlength="200" placeholder="О чём поговорим?" aria-label="Заголовок"><textarea name="content" required maxlength="10000" placeholder="Напиши свой пост…" aria-label="Текст обсуждения"></textarea><div class="message"></div><div class="form-actions"><button type="submit" class="button primary">Опубликовать</button></div></form></section>':'<div class="panel"><h3>Начни общение</h3><p>Чтобы создать обсуждение или оставить комментарий, <a class="small-link" href="/login">войди в аккаунт</a>.</p></div>')+(rows.length?rows.map(t=>'<article class="post" id="post-'+num(t.id)+'"><div class="post-head">'+avatar(t.author)+'<div><div class="post-name">'+esc(t.author)+'</div><div class="post-date">'+esc(dateText(t.created_at))+'</div></div></div><h3>'+esc(t.title)+'</h3><div class="post-content">'+esc(t.content)+'</div><div class="post-actions">'+likeButton("thread",t)+'<button class="action" data-comments="'+num(t.id)+'">▤ '+num(t.comments)+' комментариев</button>'+reportButton("thread",t)+'</div><div id="comments-'+num(t.id)+'" class="comments" hidden></div></article>').join(""):empty("Обсуждений пока нет","Стань первым, кто начнёт разговор."));
  bindForm("#thread-form",async(data)=>{await request("/fandoms/"+id+"/threads",{method:"POST",body:{title:data.get("title"),content:data.get("content")}});toast("Обсуждение опубликовано");if(valid())await threadPage(id,area,valid);});
  bindSocial(area);
  area.querySelectorAll("[data-comments]").forEach(b=>{b.onclick=()=>{const t=rows.find(r=>num(r.id)===num(b.dataset.comments));const block=$("#comments-"+num(t.id),area);if(!block.hidden){block.hidden=true;return;}block.hidden=false;showComments(t,block,b,valid);};});
}
async function showComments(thread,block,button,valid){
  try{
    const rows=await request("/threads/"+num(thread.id)+"/comments");if(!valid()||!block.isConnected)return;
    button.textContent="▤ "+rows.length+" комментариев";
    block.innerHTML=(rows.length?rows.map(c=>'<div class="comment"><strong>'+esc(c.author)+'</strong> <small>'+esc(dateText(c.created_at))+'</small><p>'+esc(c.content)+'</p><div class="post-actions">'+likeButton("comment",c)+reportButton("comment",c)+'</div></div>').join(""):'<p>Комментариев пока нет.</p>')+(user&&!thread.is_locked?'<form class="inline-form comment-form"><input name="content" required maxlength="4000" placeholder="Твой комментарий..." aria-label="Комментарий"><button type="submit">Отправить</button></form>':thread.is_locked?'<small>Обсуждение закрыто</small>':"");
    bindSocial(block);
    const form=$(".comment-form",block);if(form)form.onsubmit=async e=>{e.preventDefault();const b=$("button",form);b.disabled=true;try{await request("/threads/"+num(thread.id)+"/comments",{method:"POST",body:{content:new FormData(form).get("content")}});await showComments(thread,block,button,valid);}catch(e){toast(e.message,true);}finally{b.disabled=false;}};
  }catch(e){if(valid())block.textContent=e.message;}
}
async function chatPage(id,area,valid){
  const path="/fandoms/"+id+"/chat";
  const rows=await request(path,{auth:false});if(!valid())return;
  area.innerHTML='<section class="panel"><div class="section-heading"><div><h3>Чат сообщества</h3><p id="chat-status" role="status">Подключение…</p></div><button id="chat-refresh" class="action">↻ Обновить</button></div><div class="chat-list"></div>'+(user?'<form id="chat-form" class="inline-form"><input name="content" required maxlength="4000" placeholder="Напиши сообщение…" aria-label="Сообщение"><button type="submit" class="button primary">Отправить</button></form>':'<a href="/login" class="small-link">Войти, чтобы написать сообщение →</a>')+'</section>';
  const chat=$(".chat-list",area),status=$("#chat-status",area),messages=new Map();
  let socket=null,timer=null,stopped=false;
  function paint(incoming,force=false){
    if(!valid()||stopped)return;
    const nearBottom=chat.scrollHeight-chat.scrollTop-chat.clientHeight<100;
    incoming.forEach(m=>messages.set(num(m.id),m));
    const ordered=[...messages.values()].sort((a,b)=>num(a.id)-num(b.id));
    ordered.slice(0,Math.max(0,ordered.length-200)).forEach(m=>messages.delete(num(m.id)));
    chat.innerHTML=ordered.length?ordered.slice(-200).map(m=>'<div class="chat-message '+(user&&num(m.author_id)===num(user.id)?"mine":"")+'">'+avatar(m.author)+'<div class="bubble"><strong>'+esc(m.author)+'</strong> <small>'+esc(dateText(m.created_at))+'</small><p>'+esc(m.content)+'</p>'+(safeImage(m.artwork_image)?'<img src="'+safeImage(m.artwork_image)+'" alt="Арт">':"")+reportButton("message",m)+'</div></div>').join(""):'<p>Пока никто не написал. Начни разговор!</p>';
    if(nearBottom||force)chat.scrollTop=chat.scrollHeight;
    bindSocial(chat);
  }
  async function catchUp(){try{paint(await request(path,{auth:false}));}catch(e){if(valid()&&!stopped)toast(e.message,true);}}
  function connectLive(){
    if(!valid()||stopped)return;
    const protocol=location.protocol==="https:"?"wss:":"ws:";
    socket=new WebSocket(protocol+"//"+location.host+"/ws/chat/"+id);
    socket.onmessage=e=>{
      if(!valid()||stopped)return;
      try{
        const event=JSON.parse(e.data);
        if(event.type==="ready"){status.textContent="● В сети · сообщения в реальном времени";catchUp();}
        else if(event.type==="message")paint([event.message]);
        else if(event.type==="error")toast(event.detail,true);
      }catch{}
    };
    socket.onerror=()=>{if(!stopped)status.textContent="Связь прервана · можно обновить вручную";};
    socket.onclose=()=>{if(valid()&&!stopped){status.textContent="Переподключение…";timer=setTimeout(connectLive,2000);}};
  }
  stopChat=()=>{stopped=true;clearTimeout(timer);if(socket)socket.close();stopChat=()=>{};};
  $("#chat-refresh",area).onclick=catchUp;
  const form=$("#chat-form",area);
  if(form)form.onsubmit=async e=>{
    e.preventDefault();const button=$("button",form),input=$("input",form);
    button.disabled=true;
    try{const row=await request(path,{method:"POST",body:{content:input.value}});if(valid()&&!stopped){paint([row],true);input.value="";input.focus();}}
    catch(error){toast(error.message,true);}finally{button.disabled=false;}
  };
  paint(rows,true);connectLive();
}
async function artPage(id,area,valid){
  const rows=await request("/fandoms/"+id+"/artworks");if(!valid())return;
  const canUpload=user&&["creator","admin"].includes(user.role.name);
  area.innerHTML=(canUpload?'<section class="panel"><h3>Загрузи свой арт</h3><p style="margin-bottom:14px">JPG, PNG или WEBP до 5 МБ. Выбирай только работы, которые можешь публиковать.</p><form id="art-form" class="form-stack"><label class="field">Название<input name="title" required maxlength="150"></label><label class="field">Описание<textarea name="description" maxlength="2000"></textarea></label><label class="field">Изображение<input name="image" type="file" accept="image/jpeg,image/png,image/webp" required></label><div class="message"></div><div class="form-actions"><button type="submit" class="button primary">Загрузить</button></div></form></section>':'<div class="panel"><h3>Галерея творцов</h3><p>Загружать изображения могут творцы и администраторы. Лайки доступны всем участникам.</p></div>')+(rows.length?'<div class="gallery">'+rows.map(a=>'<article class="art-card">'+(safeImage(a.image_path)?'<a href="'+safeImage(a.image_path)+'" target="_blank" rel="noopener"><img src="'+safeImage(a.image_path)+'" alt="'+esc(a.title)+'"></a>':"")+'<div class="art-info"><h3>'+esc(a.title)+'</h3><p>'+esc(a.description)+'</p><small>'+esc(a.author)+'</small><div class="post-actions">'+likeButton("artwork",a)+reportButton("artwork",a)+'</div></div></article>').join("")+'</div>':empty("Пока нет артов","Здесь появятся работы участников."));
  bindForm("#art-form",async(data)=>{await request("/fandoms/"+id+"/artworks",{method:"POST",body:data,form:true});toast("Арт опубликован");if(valid())await artPage(id,area,valid);});
  bindSocial(area);
}
async function moderation(version){
  markNav("");
  if(!user||!["admin","moderator"].includes(user.role.name)){main.innerHTML=empty("Нет доступа","Раздел доступен модераторам и администраторам.");return;}
  const rows=await request("/reports/");
  const accounts=user.role.name==="admin"?await request("/auth/users/export"):[];
  if(version!==screenVersion)return;
  const userOptions=accounts.filter(a=>num(a.id)!==num(user.id)).map(a=>'<option value="'+num(a.id)+'">'+esc(a.username)+' · №'+num(a.id)+' · '+esc(roleNames[a.role.name])+'</option>').join("");
  main.innerHTML='<a class="back" href="/">← На главную</a><div class="section-heading"><h1>Модерация</h1></div><div class="stack"><section class="panel"><h3>Блокировка / разблокировка</h3><form id="ban-form" class="form-stack"><label class="field">ID пользователя<input type="number" name="user" min="1" required></label><label class="field">Действие<select name="ban"><option value="true">Блокировать</option><option value="false">Разблокировать</option></select></label><label class="field">Причина<input name="reason" required maxlength="1000"></label><div class="message"></div><button type="submit" class="button primary">Применить</button></form></section>'+(user.role.name==="admin"?'<section class="panel"><h3>Управление ролями</h3><p>Творец автоматически выдаётся через 24 часа. Выбери «Участник (снять роль)», чтобы отменить автоповышение.</p><form id="role-form" class="form-stack"><label class="field">Пользователь<select name="user" required><option value="">Выбери аккаунт</option>'+userOptions+'</select></label><label class="field">Роль<select name="role"><option value="user">Участник (снять роль)</option><option value="creator">Творец</option><option value="moderator">Модератор</option><option value="admin">Администратор</option><option value="auto">Автоматическая роль (24 часа)</option></select></label><div class="message"></div><button type="submit" class="button primary">Назначить</button></form></section>':"")+'<h2>Жалобы</h2>'+(rows.length?rows.map(r=>'<article class="panel report-card"><h3>Жалоба №'+num(r.id)+'</h3><p>'+esc(r.reason)+'</p><small>На пользователя №'+num(r.reported_user_id)+' · '+esc(r.status)+'</small>'+(r.status==="pending"?'<div class="post-actions"><button class="action" data-decision="resolved" data-id="'+num(r.id)+'">Решена</button><button class="action" data-decision="rejected" data-id="'+num(r.id)+'">Отклонить</button></div>':"")+'</article>').join(""):empty("Жалоб пока нет","Новые жалобы появятся здесь."))+'</div>';
  bindForm("#ban-form",async(data,form)=>{await request("/auth/users/"+num(data.get("user"))+"/ban",{method:"PUT",body:{is_banned:data.get("ban")==="true",reason:data.get("reason")}});setMessage($(".message",form),"Действие выполнено.");});
  bindForm("#role-form",async(data,form)=>{
    const account=await request("/auth/users/"+num(data.get("user"))+"/role",{method:"PUT",body:{role:data.get("role")}});
    const option=Array.from(form.elements.user.options).find(o=>num(o.value)===num(account.id));
    if(option)option.textContent=account.username+" · №"+account.id+" · "+roleNames[account.role.name];
    setMessage($(".message",form),"Текущая роль: "+roleNames[account.role.name]+(account.role_manually_set?" (вручную)":" (автоматически)"));
  });
  main.querySelectorAll("[data-decision]").forEach(b=>b.onclick=async()=>{try{await request("/reports/"+b.dataset.id,{method:"PUT",body:{status:b.dataset.decision}});toast("Жалоба обработана");render();}catch(e){toast(e.message,true);}});
}
async function render(){
  stopChat();
  const version=++screenVersion;main.innerHTML='<div class="loading">Загрузка…</div>';
  const path=location.pathname;
  try{
    // При переходе на страницу обновляем текущую роль с сервера.
    if(tokens)await getUser();
    if(version!==screenVersion)return;
    if(path==="/")await home(version);
    else if(/^\/community\/\d+$/.test(path))await community(num(path.split("/").pop()),version);
    else if(["/login","/register","/verify"].includes(path))authPage(path.slice(1));
    else if(path==="/profile")profile();
    else if(path==="/moderation")await moderation(version);
    else main.innerHTML=empty("Страница не найдена","Вернись к обзору.");
  }catch(error){if(version===screenVersion)errorPage(error);}
}
window.addEventListener("pagehide",()=>stopChat());
(async()=>{try{const config=await request("/health",{auth:false});if(config.demo){const banner=document.createElement("div");banner.className="demo-notice";banner.textContent="УЧЕБНЫЙ РЕЖИМ · отдельная база данных · логины в окне запуска";document.body.prepend(banner);}}catch{}await getUser();try{catalog=await request("/fandoms/",{auth:false});sideCommunities();}catch{}await render();})();
