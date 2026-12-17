(function(){
var BASE=document.body.dataset.base||'';
function get(k,d){try{var v=localStorage.getItem(k);return v===null?d:JSON.parse(v)}catch(e){return d}}
function set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
// greeting
var h=document.getElementById('hello');
if(h){var hr=new Date().getHours();h.textContent=hr<12?'காலை வணக்கம்':hr<17?'மதிய வணக்கம்':'மாலை வணக்கம்';}
// reading progress: {key:{p:0..1,t:time,title}}
var prog=get('sc-progress',{});
document.querySelectorAll('[data-ch]').forEach(function(a){var p=prog[a.dataset.ch];if(p&&p.p>0.9)a.classList.add('done')});
var books=null;
function withBooks(cb){if(books)return cb(books);fetch(BASE+'/assets/books.json').then(function(r){return r.json()}).then(function(j){books=j;cb(j)}).catch(function(){})}
var recent=Object.keys(prog).map(function(k){return Object.assign({k:k},prog[k])}).sort(function(a,b){return b.t-a.t});
var lib=document.getElementById('lib'),cont=document.getElementById('cont');
if(recent.length&&(lib||cont))withBooks(function(B){
  var seen={},rows=[];
  recent.forEach(function(r){var s=r.k.split('/')[0];if(!seen[s]&&B[s]){seen[s]=1;rows.push(r)}});
  if(lib)lib.innerHTML=rows.map(function(r){var s=r.k.split('/')[0];return '<a href="'+BASE+'/books/'+r.k+'/" title="'+B[s].t.replace(/"/g,'')+'"><span class="cv" style="width:100%;height:100%">'+B[s].c+'</span></a>'}).join('');
  if(cont&&rows.length){var r=rows[0],s=r.k.split('/')[0];
    var a=document.createElement('a');a.className='tile';a.href=BASE+'/books/'+r.k+'/';a.style.maxWidth='520px';a.style.marginTop='18px';
    a.innerHTML='<span class="cv">'+B[s].c+'</span><b></b><small>தொடர்ந்து படியுங்கள்</small><i style="width:'+Math.round((r.p||0)*100)+'%"></i>';
    a.querySelector('b').textContent=B[s].t+' · அத். '+r.k.split('/')[1];cont.appendChild(a);}
});
// share: phone share sheet when there is one, else the WhatsApp link
document.querySelectorAll('[data-share]').forEach(function(a){a.addEventListener('click',function(ev){
  if(navigator.share){ev.preventDefault();navigator.share({title:document.title,text:a.dataset.text,url:a.dataset.share}).catch(function(){})}})});
// search
var q=document.getElementById('q'),res=document.getElementById('res');
if(q&&res){
  var idx=null,norm=function(t){return (t||'').toLowerCase().replace(/[\u200c\u200d]/g,'')};
  function esc(t){return t.replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function show(){var v=norm(q.value).trim();
    try{history.replaceState(null,'',v?'?q='+encodeURIComponent(q.value):location.pathname)}catch(e){}
    if(!v){res.innerHTML='';return}
    var words=v.split(/\s+/);
    var hits=idx.filter(function(r){var h=norm(r.t+' '+r.s+' '+r.x);return words.every(function(w){return h.indexOf(w)>=0})});
    hits.sort(function(a,b){return (a.k==='b'?0:1)-(b.k==='b'?0:1)});
    withBooks(function(B){
      res.innerHTML=hits.length?hits.slice(0,60).map(function(r){var cv=B[r.c]?B[r.c].c:'';
        return '<a href="'+BASE+r.u+'"><span class="cv">'+cv+'</span><span><b>'+esc(r.t)+'</b><small><span class="k">'+(r.k==='b'?'நூல்':'அத்தியாயம்')+'</span>'+esc(r.s)+'</small></span></a>'}).join('')
        :'<p>"'+esc(q.value)+'" — எதுவும் கிடைக்கவில்லை. வேறு சொல்லில் தேடிப் பாருங்கள்.</p>';});
  }
  fetch(BASE+'/assets/search.json').then(function(r){return r.json()}).then(function(j){idx=j;
    var m=location.search.match(/[?&]q=([^&]*)/);if(m){q.value=decodeURIComponent(m[1].replace(/\+/g,' '))}
    show();q.addEventListener('input',show)});
  q.focus();
}
// reader
var text=document.getElementById('text');
if(text){
  var body=document.body,mode=get('sc-mode','paper'),fs=get('sc-fs',18);
  function setMode(m){body.classList.remove('paper','sepia','night');body.classList.add(m);set('sc-mode',m);
    document.querySelectorAll('#mode button').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.m===m)})}
  function setFs(v){fs=Math.min(26,Math.max(14,v));document.documentElement.style.setProperty('--fs',fs+'px');set('sc-fs',fs)}
  setMode(mode);setFs(fs);
  document.querySelectorAll('#mode button').forEach(function(b){b.onclick=function(){setMode(b.dataset.m)}});
  document.querySelectorAll('[data-z]').forEach(function(b){b.onclick=function(){setFs(fs+2*(+b.dataset.z))}});
  var key=text.dataset.key,bar=document.getElementById('pbar'),saved=prog[key];
  if(saved&&saved.y&&saved.p<0.98)window.scrollTo(0,saved.y*(document.documentElement.scrollHeight-innerHeight));
  var tmr;
  function onScroll(){var max=document.documentElement.scrollHeight-innerHeight,p=max>0?scrollY/max:1;bar.style.width=(p*100)+'%';
    clearTimeout(tmr);tmr=setTimeout(function(){var all=get('sc-progress',{});all[key]={p:p,y:p,t:Date.now()};set('sc-progress',all)},400)}
  addEventListener('scroll',onScroll,{passive:true});onScroll();
}
})();

// book preview: hold the pointer on a book (or long-press on a phone) to see its summary
(function(){
  var pop=null,timer=null,hideT=null,cur=null,suppress=false;
  function make(){pop=document.createElement('div');pop.className='pv';pop.setAttribute('role','dialog');document.body.appendChild(pop);
    pop.addEventListener('mouseenter',function(){clearTimeout(hideT)});pop.addEventListener('mouseleave',hide);}
  function show(a){if(!a.dataset.pv)return;if(!pop)make();cur=a;
    pop.innerHTML='<b></b><span class="pa"></span><p></p><a class="btn pr">படிக்கத் தொடங்குங்கள் →</a><button class="px" aria-label="மூடு">×</button>';
    pop.querySelector('b').textContent=a.dataset.t;pop.querySelector('.pa').textContent=a.dataset.a+' · '+a.dataset.n+' அத்தியாயங்கள்';
    pop.querySelector('p').textContent=a.dataset.pv;pop.querySelector('.pr').href=a.href;pop.querySelector('.px').onclick=hide;
    var r=a.getBoundingClientRect(),w=Math.min(380,innerWidth-24);pop.style.width=w+'px';
    var mob=innerWidth<700;
    if(mob){pop.style.left='12px';pop.style.right='12px';pop.style.width='auto';pop.style.top='';pop.style.bottom='calc(84px + env(safe-area-inset-bottom))';pop.classList.add('sheet');}
    else{pop.classList.remove('sheet');pop.style.bottom='';pop.style.right='';var x=r.right+12;if(x+w>innerWidth-12)x=r.left-w-12;if(x<12)x=12;pop.style.left=x+'px';
      pop.style.top=Math.max(12,Math.min(r.top,innerHeight-pop.offsetHeight-12))+'px';}
    requestAnimationFrame(function(){pop.classList.add('on')});
    if(!mob)requestAnimationFrame(function(){pop.style.top=Math.max(12,Math.min(r.top,innerHeight-pop.offsetHeight-12))+'px'});}
  function hide(){clearTimeout(timer);if(pop)pop.classList.remove('on');cur=null}
  document.querySelectorAll('a.sq[data-pv]').forEach(function(a){
    a.addEventListener('mouseenter',function(){clearTimeout(hideT);clearTimeout(timer);timer=setTimeout(function(){show(a)},1200)});
    a.addEventListener('mouseleave',function(){clearTimeout(timer);hideT=setTimeout(hide,250)});
    var sx,sy;
    a.addEventListener('touchstart',function(ev){var t=ev.touches[0];sx=t.clientX;sy=t.clientY;clearTimeout(timer);timer=setTimeout(function(){suppress=true;show(a);if(navigator.vibrate)navigator.vibrate(15)},550)},{passive:true});
    a.addEventListener('touchmove',function(ev){var t=ev.touches[0];if(Math.abs(t.clientX-sx)>10||Math.abs(t.clientY-sy)>10)clearTimeout(timer)},{passive:true});
    a.addEventListener('touchend',function(){clearTimeout(timer)});
    a.addEventListener('contextmenu',function(ev){if(suppress||cur)ev.preventDefault()});
    a.addEventListener('click',function(ev){if(suppress){ev.preventDefault();suppress=false}});
  });
  document.addEventListener('touchstart',function(ev){if(pop&&cur&&!pop.contains(ev.target)&&!cur.contains(ev.target))hide()},{passive:true});
  document.addEventListener('keydown',function(ev){if(ev.key==='Escape')hide()});
  addEventListener('scroll',function(){if(cur&&innerWidth>=700)hide()},{passive:true});
})();
