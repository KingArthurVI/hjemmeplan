#!/usr/bin/env python3
"""Build the Hjemmeplan PWA (index.html) from the Claude artifact page (src/artifact.html).

Swaps Claude's storage for Supabase (tables hp_*), adds sign-in, household code,
install metadata and realtime sync. Run: python3 build.py
"""
import pathlib, re
D = pathlib.Path(__file__).resolve().parent
s = (D / "src" / "artifact.html").read_text()

def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)

rep('<meta name="viewport" content="width=device-width,initial-scale=1">',
    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')
rep('<title>Hjemmeplan</title>', '''<title>Hjemmeplan</title>
<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="#3b1f3a">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Hjemmeplan">
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">''')
s = re.sub(r'<meta name="claude:search"[^>]*>\n', '', s)
rep('header{background:var(--top);color:var(--topink);padding:12px 16px 14px}',
    'header{background:var(--top);color:var(--topink);padding:calc(12px + env(safe-area-inset-top,0px)) 16px 14px}')

# sign-in + household screens
rep('<div id="sheet">', '''<div id="gate" hidden>
<style>
#gate{position:fixed;inset:0;z-index:30;background:var(--top);color:var(--topink);display:grid;place-items:center;padding:24px;padding-top:calc(24px + env(safe-area-inset-top,0px));overflow:auto}
#gate[hidden]{display:none}
#gate form{width:100%;max-width:380px}
#gate h1{font-size:44px;margin-bottom:6px}
#gate p{opacity:.85;margin:0 0 16px}
#gate label{display:block;font-size:14px;margin:10px 0 4px;opacity:.85}
#gate input{width:100%;height:50px;border-radius:12px;border:1px solid rgba(255,255,255,.25);background:rgba(0,0,0,.25);color:#fff;padding:0 14px;font-size:16px}
#gate .row{margin-top:16px}
#gate .btn{flex:1}
#gate .btn.g{background:transparent;color:#fff;border:1px solid rgba(255,255,255,.35)}
#gate .err{min-height:22px;color:#ffc7b3;font-size:14px;margin-top:10px}
</style>
<form id="lgForm">
  <h1>Hjemmeplan</h1>
  <p>Middager, handlelister, budsjett og husarbeid, delt mellom dere to.</p>
  <label for="lgMail">E-post</label><input id="lgMail" type="email" autocomplete="email" required>
  <label for="lgPw">Passord</label><input id="lgPw" type="password" autocomplete="current-password" minlength="6" required>
  <div class="row"><button class="btn" id="lgIn">Logg inn</button><button type="button" class="btn g" id="lgUp">Lag bruker</button></div>
  <div class="err" id="lgErr" role="alert"></div>
</form>
<form id="hhForm" hidden>
  <h1>Bli med</h1>
  <p>Skriv inn koden fra samboeren (Budsjett → Deling), eller lag en ny.</p>
  <label for="hhCode">Husholdningskode</label><input id="hhCode" autocomplete="off" autocapitalize="characters" maxlength="6" placeholder="F.eks. A1B2C3">
  <div class="row"><button class="btn" id="hhJoin">Bli med</button><button type="button" class="btn g" id="hhNew">Lag ny husholdning</button></div>
  <div class="err" id="hhErr" role="alert"></div>
  <button type="button" class="btn g" id="hhOut" style="margin-top:18px;width:100%">Logg ut</button>
</form>
</div>
<div id="sheet">''')

# Supabase storage
start = s.index('const boot=async()=>{')
end = s.index('\n};\n', start) + len('\n};\n')
s = s[:start] + r'''let sb=null,HH=null,UID=null;
/* Endringer vises med en gang og legges i en kø på telefonen. Køen sendes i rekkefølge, og blir liggende
   til dere er på nett igjen (f.eks. i butikken uten dekning), også om appen lukkes. */
const QK='hjemmeplan-queue';
let Q=[];try{Q=JSON.parse(lsGet(QK)||'[]');if(!Array.isArray(Q))Q=[]}catch(e){Q=[]}
const saveQ=()=>lsSet(QK,JSON.stringify(Q));
const saveCache=()=>lsSet('hjemmeplan-cache',JSON.stringify(S));
function applyOp(o){
  if(o.op==='delete'){const x={...S[o.col]};delete x[o.id];S[o.col]=x}
  else S[o.col]={...S[o.col],[o.id]:o.op==='update'?merge(S[o.col][o.id]||{},o.data):o.data};
}
const netErr=e=>!navigator.onLine||!e||!e.code||/fetch|network|load failed|timed? ?out/i.test(String(e.message||e));
function syncState(){setSync(Q.length?(Q.length===1?'1 endring':Q.length+' endringer')+' venter på nett':'Delt og synkronisert')}
let flushing=false;
async function flush(){
  if(flushing||!HH||!Q.length){if(!flushing)syncState();return}
  flushing=true;let failed=false;
  try{
    while(Q.length){
      const o=Q[0];let r;
      try{
        if(o.op==='delete')r=await sb.from('hp_docs').delete().eq('household',HH.id).eq('col',o.col).eq('id',o.id);
        else if(o.op==='update')r=await sb.rpc('hp_patch',{p_col:o.col,p_id:o.id,p_patch:o.data});
        else r=await sb.from('hp_docs').upsert({household:HH.id,col:o.col,id:o.id,data:o.data,updated_at:new Date().toISOString()});
      }catch(e){r={error:e}}
      if(r.error&&netErr(r.error)){if(!flush.warned){flush.warned=true;toast('Uten nett. Endringene lagres når dere er på nett igjen.')}return}
      Q.shift();saveQ();
      if(r.error){failed=true;console.warn(r.error)}
    }
    flush.warned=false;
  }finally{flushing=false;syncState()}
  if(failed){toast('En endring kunne ikke lagres.');loadAll().catch(()=>{})}
}
async function sbWrite(col,id,data,op){
  const o={col,id,data,op};
  applyOp(o);Q.push(o);saveQ();saveCache();render();
  await flush();
}
async function loadAll(){
  const rows=[];
  for(let f=0;;f+=1000){
    const{data,error}=await sb.from('hp_docs').select('col,id,data').eq('household',HH.id).range(f,f+999);
    if(error)throw error;rows.push(...data);if(data.length<1000)break;
  }
  const n={plan:{},checks:{},chores:{},extras:{},spend:{},settings:{}};
  rows.forEach(r=>{if(n[r.col])n[r.col][r.id]=r.data});
  Object.assign(S,n);Q.forEach(applyOp);Object.keys(S).forEach(c=>loaded[c]=true);
  saveCache();syncState();render();
  if(Q.length)flush();
}
async function startHH(h){
  HH=h;$('#gate').hidden=true;mode='sb';
  lsSet('hjemmeplan-hh',JSON.stringify({id:h.id,code:h.code,uid:UID}));
  try{Object.assign(S,JSON.parse(lsGet('hjemmeplan-cache')||'{}'))}catch(e){}
  render();
  try{await loadAll()}catch(e){setSync('Uten nett: viser siste kopi')}
  whoAmI();
  sb.channel('hp-'+h.id).on('postgres_changes',{event:'*',schema:'public',table:'hp_docs',filter:'household=eq.'+h.id},p=>{
    const r=p.eventType==='DELETE'?p.old:p.new;if(!r||!S[r.col])return;
    if(p.eventType==='DELETE'){const o={...S[r.col]};delete o[r.id];S[r.col]=o}else S[r.col]={...S[r.col],[r.id]:r.data};
    Q.filter(o=>o.col===r.col&&o.id===r.id).forEach(applyOp);
    render();
  }).subscribe(st=>{if(st==='SUBSCRIBED')flush().then(()=>loadAll()).catch(()=>{})});
  const sync=()=>flush().then(()=>loadAll()).catch(()=>{});
  addEventListener('online',sync);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)sync()});
  setInterval(()=>{if(Q.length)flush()},20000);
}
/* Appen vet hvem som er logget inn. settings/who kobler bruker til navn 1 eller 2.
   Har telefonen et valg fra før, brukes det. Ellers blir den som laget husholdningen navn 1. */
async function whoAmI(){
  const w=S.settings.who?.items||{};
  if(w[UID]===0||w[UID]===1){meIdx=w[UID]}
  else{
    let i=meIdx===0||meIdx===1?meIdx:-1;
    if(i<0){const{data}=await sb.from('hp_members').select('user_id').eq('household',HH.id).order('joined_at');
      const j=(data||[]).findIndex(r=>r.user_id===UID);if(j<0||j>1)return;i=j;
      if(Object.values(w).includes(i))i=1-i;}
    meIdx=i;write('settings','who',{items:{[UID]:i}},'update');
  }
  lsSet('hjemmeplan-me',meIdx);render();
}
const boot=async()=>{
  const C=window.TK_CONFIG||{};
  if(!window.supabase||!C.url){setSync('Mangler oppsett for databasen');return}
  sb=window.supabase.createClient(C.url,C.key,{auth:{persistSession:true,autoRefreshToken:true}});
  const gate=$('#gate'),lg=$('#lgForm'),hh=$('#hhForm');
  let started=false;
  const afterLogin=async()=>{
    if(started)return;started=true;
    // getSession leses fra telefonen, så appen åpner også uten nett
    const{data:{session:ss}}=await sb.auth.getSession();UID=ss&&ss.user&&ss.user.id;
    let cached=null;try{cached=JSON.parse(lsGet('hjemmeplan-hh')||'null')}catch(e){}
    const{data,error}=await sb.from('hp_members').select('household,hp_households(id,code)').eq('user_id',UID).maybeSingle();
    if(!error&&data&&data.hp_households){startHH(data.hp_households);return}
    if(error&&cached&&cached.uid===UID){startHH(cached);return}
    if(error){started=false;setSync('Får ikke kontakt. Sjekk nettet.');setTimeout(afterLogin,5000);return}
    gate.hidden=false;lg.hidden=true;hh.hidden=false;
  };
  const{data:{session}}=await sb.auth.getSession();
  if(session)afterLogin();else{gate.hidden=false;setSync('Ikke logget inn')}
  sb.auth.onAuthStateChange((ev,ses)=>{if(ses&&ev==='SIGNED_IN')afterLogin();if(ev==='SIGNED_OUT'){['hjemmeplan-queue','hjemmeplan-cache','hjemmeplan-hh'].forEach(k=>{try{localStorage.removeItem(k)}catch(e){}});location.reload()}});
  const msg=e=>{const m=String(e&&e.message||e);return/Invalid login/i.test(m)?'Feil e-post eller passord.':/already registered/i.test(m)?'Det finnes allerede en bruker med denne e-posten. Trykk «Logg inn».':/Password/i.test(m)?'Passordet må ha minst 6 tegn.':/ukjent kode/i.test(m)?'Fant ingen husholdning med den koden.':/full/i.test(m)?'Husholdningen har allerede to medlemmer.':/fetch|network/i.test(m)?'Får ikke kontakt. Sjekk nettet.':m};
  lg.addEventListener('submit',async e=>{e.preventDefault();$('#lgErr').textContent='Logger inn …';
    const{error}=await sb.auth.signInWithPassword({email:$('#lgMail').value.trim(),password:$('#lgPw').value});
    $('#lgErr').textContent=error?msg(error):''});
  $('#lgUp').addEventListener('click',async()=>{if(!lg.reportValidity())return;$('#lgErr').textContent='Lager bruker …';
    const{data,error}=await sb.auth.signUp({email:$('#lgMail').value.trim(),password:$('#lgPw').value});
    $('#lgErr').textContent=error?msg(error):data.session?'':'Sjekk e-posten din for å bekrefte brukeren, og logg så inn.'});
  hh.addEventListener('submit',async e=>{e.preventDefault();const c=$('#hhCode').value.trim();if(!c){$('#hhErr').textContent='Skriv inn koden.';return}
    $('#hhErr').textContent='Kobler til …';const{data,error}=await sb.rpc('hp_join',{p_code:c});
    if(error)$('#hhErr').textContent=msg(error);else startHH(data)});
  $('#hhNew').addEventListener('click',async()=>{$('#hhErr').textContent='Lager husholdning …';const{data,error}=await sb.rpc('hp_create');
    if(error)$('#hhErr').textContent=msg(error);else{startHH(data);setTimeout(()=>toast('Husholdningskoden er '+data.code+'. Gi den til samboeren.'),400)}});
  $('#hhOut').addEventListener('click',()=>sb.auth.signOut());
  document.addEventListener('click',e=>{if(e.target.closest('#logout'))sb.auth.signOut()});
};
''' + s[end:]

rep("  if(!db){toast('Ikke koblet til ennå. Prøv igjen om litt.');return}",
    "  if(mode==='sb')return sbWrite(col,id,data,op);\n  if(!db){toast('Ikke koblet til ennå. Prøv igjen om litt.');return}")
rep('''<div class="card"><b>Deling</b><p class="note">Del siden i claude.ai med samboeren, med redigeringstilgang.</p></div>''',
    '''<div class="card"><b>Deling</b><p class="note">Husholdningskode: <b style="font-size:20px;color:var(--ink);letter-spacing:.05em">${esc(HH?HH.code:'')}</b><br>Samboeren lager bruker og skriver inn koden.</p><button class="btn g s" id="logout">Logg ut</button></div>''')

rep('<script>\n{', '<script src="config.js"></script>\n<script src="supabase.js"></script>\n<script>\n{')
rep('route();\nboot();\n}\n</script>', 'route();\nboot();\n}\nif("serviceWorker" in navigator)addEventListener("load",()=>navigator.serviceWorker.register("sw.js").catch(()=>{}));\n</script>')
rep("$('#me').onclick=()=>{meIdx=meIdx===0?1:0;lsSet('hjemmeplan-me',meIdx);render()};",
    "$('#me').tabIndex=-1;$('#me').style.pointerEvents='none';")
rep("$('#me').textContent=meIdx>=0?'Jeg er '+meName():'Hvem er du?';","$('#me').textContent=meName();$('#me').hidden=meIdx<0;")
rep("if(choreFilter==='mine'&&meIdx<0)h+=`<div class=\"banner\">Trykk «Hvem er du?» øverst for å velge hvem som bruker denne telefonen.</div>`;","")
(D / "index.html").write_text(s)
print("wrote", len(s))
