(function(){
// Chapter pages store only the text: buttons, share link, AI note and comments box are added here (old saved pages already have them)
(function(){var d=document,t=d.getElementById('text'),r=d.querySelector('header.rbar');if(!t||!t.dataset.key)return;
  var k=t.dataset.key.split('/'),h1=t.querySelector('h1'),api=d.body.dataset.api,B=d.body.dataset.base||'';
  if(!t.dataset.book)t.dataset.book=k[0];if(!t.dataset.title&&h1)t.dataset.title=h1.textContent;
  if(r&&!d.getElementById('aa'))r.insertAdjacentHTML('beforeend','<button class="rbtn" id="tts" aria-label="வாசித்துக் காட்டு" title="வாசித்துக் காட்டு">🔊</button><button class="rbtn" id="aa" aria-label="வாசிப்பு அமைப்புகள்" aria-expanded="false">Aa</button>');
  var en=t.querySelector('.endbox'),bt=r&&r.querySelector('.rt b');
  if(en&&!en.querySelector('.wa')){var u=(d.querySelector('link[rel=canonical]')||location).href,x=t.dataset.title+' – '+(bt?bt.textContent:'')+' (தமிழில்):',a=d.createElement('a');
    a.className='btn ghost wa';a.rel='noopener';a.dataset.share=u;a.dataset.text=x;a.href='https://wa.me/?text='+encodeURIComponent(x+' '+u);a.innerHTML='<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 18.2a8.2 8.2 0 0 1-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8-.2-.1-.4-.1-.6.1l-.8 1c-.1.2-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.3-.4.3-.4.7-1.3.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.1 5.1 0 0 0 1.1 2.7 11.7 11.7 0 0 0 4.5 4c1.7.7 2.3.8 3.2.6a2.7 2.7 0 0 0 1.8-1.3 2.2 2.2 0 0 0 .2-1.3c-.1-.1-.3-.2-.5-.3z"/></svg> பகிருங்கள்';en.appendChild(a)}
  var n=t.querySelector('.note[data-ai]');
  if(n){n.insertAdjacentHTML('afterbegin','AI உதவியுடன் மொழிபெயர்க்கப்பட்டது. பிழை கண்டால் <a rel="noopener">இங்கே சொல்லுங்கள்</a> — திருத்துகிறோம். ');
    n.querySelector('a').href='https://github.com/Viswa8699/Sharedchapter/issues/new?title='+encodeURIComponent('பிழை: '+k[0]+' அத். '+k[1])+'&body='+encodeURIComponent('எந்த வரி / என்ன தவறு / சரியான சொல்:\n\n')}
  if(api&&!d.getElementById('comments')){var c=d.createElement('section');c.className='cm';c.id='comments';c.dataset.slug=k[0];c.dataset.ch=k[1];
    c.innerHTML='<h2>வாசகர் கருத்துகள்</h2><div class="cmform"></div><div class="cmlist"></div>';t.after(c)}
})();
// Aa settings panel: the same on every chapter page, so it is added here and not stored 13,000 times
var rb=document.querySelector('header.rbar');
if(rb&&!document.getElementById('panel'))rb.insertAdjacentHTML('beforeend','<div class="panel" id="panel" hidden><p>பின்னணி</p><div class="seg" id="mode"><button data-m="paper">காகிதம்</button><button data-m="sepia">செபியா</button><button data-m="night">இரவு</button></div><p>எழுத்து அளவு</p><div class="seg"><button data-z="-1" aria-label="எழுத்து சிறியது">அ−</button><span id="fsv"></span><button data-z="1" aria-label="எழுத்து பெரியது">அ+</button></div><p>வரி இடைவெளி</p><div class="seg" id="lh"><button data-l="1.5">நெருக்கம்</button><button data-l="1.75">இயல்பு</button><button data-l="2.1">விசாலம்</button></div><p>படிக்கும் முறை</p><div class="seg" id="flow"><button data-w="page">பக்கம் பக்கமாக</button><button data-w="scroll">கீழே உருட்டு</button></div><p>எழுத்து வகை</p><div class="seg" id="ff"><button data-f="serif">அச்சு</button><button data-f="sans">எளிய</button></div></div>');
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
  if(cont&&rows.length){var f=document.getElementById('feat');if(f)f.hidden=true;
    var rs=document.createElement('section');rs.className='row sec krec';
      rs.innerHTML='<div class="shh"><h2>சமீபத்தில் படித்தவை</h2><a class="more" href="'+BASE+'/library/">எல்லாம் ›</a></div><div class="shelf">'+rows.slice(0,12).map(function(x){var t=x.k.split('/')[0];
        return '<a class="sq" href="'+BASE+'/books/'+x.k+'/"><span class="cv">'+B[t].c+'</span><b>'+B[t].t.replace(/</g,'&lt;')+'</b><span>'+(B[t].a||'').replace(/</g,'&lt;')+'</span></a>'}).join('')+'</div>';
      cont.appendChild(rs)}
});
// the book read last: a small cover in the bottom bar, where the search button is for new readers
(function(){var n=document.querySelector('.tabs'),s=n&&n.querySelector('[data-srch]');if(!s||!recent.length)return;
  function put(r,b){var a=document.createElement('a'),pc=Math.max(3,Math.min(100,Math.round((Math.max(0,+r.k.split('/')[1]-(b.f||1))+(r.p||0))/b.n*100)));
    a.className='tab last';a.href=BASE+'/books/'+r.k+'/';a.setAttribute('aria-label','தொடர்ந்து படிக்க: '+b.t);a.title=b.t;
    a.innerHTML='<span class="cv">'+b.c.replace(' loading="lazy"','')+'<i style="width:'+pc+'%"></i></span><span class="ll">தொடர்ந்து படிக்க</span>';n.classList.add('haslast');s.after(a)}
  var r=recent[0],sl=r.k.split('/')[0],L=get('sc-last',null);
  if(L&&L.s===sl&&L.b&&L.v===1)return put(r,L.b);
  withBooks(function(B){var i=0;while(i<recent.length&&!B[recent[i].k.split('/')[0]])i++;if(i===recent.length)return;var x=recent[i],k=x.k.split('/')[0];set('sc-last',{v:1,s:k,b:B[k]});put(x,B[k])})})();
// most read: count one read per book per day on this phone; the home page shows the book read most in the last 14 days
(function(){var API=document.body.dataset.api;if(!API)return;
  var t=document.getElementById('text'),day=new Date().toISOString().slice(0,10);
  if(t&&t.dataset.key){var slug=t.dataset.key.split('/')[0],vk='sc-v-'+slug;
    try{if(localStorage.getItem(vk)!==day){localStorage.setItem(vk,day);
      fetch(API+'/view',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({slug:slug}),keepalive:true}).catch(function(){})}}catch(e){}}
  var f=document.getElementById('feat');if(!f)return;
  fetch(API+'/popular').then(function(r){return r.json()}).then(function(list){withBooks(function(B){
    var top=(list||[]).filter(function(x){return B[x.slug]})[0];if(!top||top.slug===f.dataset.slug)return;var s=top.slug;
    var u=BASE+'/books/'+s+'/';f.dataset.slug=s;
    var cv=f.querySelector('.fcv');cv.href=u;cv.innerHTML=B[s].c;
    var h=f.querySelector('.ft a');h.href=u;h.textContent=B[s].t;
    f.querySelector('.fa').textContent=B[s].a||'';f.querySelector('.fn').textContent=B[s].n+' அத்தியாயங்கள்';
    f.querySelector('.btn').href=u+(B[s].f||1)+'/';
  })}).catch(function(){});
})();
// book page: the read button goes back to where the reader stopped
var go=document.querySelector('[data-go]');
if(go){var ga=go.querySelector('a'),gk=recent.filter(function(r){return r.k.indexOf(go.dataset.go+'/')===0})[0];
  if(ga&&gk){var gl=[].slice.call(document.querySelectorAll('.chs [data-ch]')),gi=gl.findIndex(function(a){return a.dataset.ch===gk.k});
    if(gi>=0){if(gk.p>0.97&&gl[gi+1])gi++;ga.href=gl[gi].href;ga.textContent='தொடர்ந்து படிக்க · அத்தியாயம் '+gl[gi].querySelector('.no').textContent}}}
// share: phone share sheet when there is one, else the WhatsApp link
document.querySelectorAll('[data-share]').forEach(function(a){a.addEventListener('click',function(ev){
  if(navigator.share){ev.preventDefault();navigator.share({title:document.title,text:a.dataset.text,url:a.dataset.share}).catch(function(){})}})});
// search
var q=document.getElementById('q'),res=document.getElementById('res');
if(q&&res){
  var idx=null,norm=function(t){return (t||'').toLowerCase().replace(/[\u200c\u200d]/g,'')};
  // Tanglish: "ponniyin selvan", "kalki", "frankenstein" -> consonant outline, same as skel() in build.py
  function lsk(t){t=(t||'').toLowerCase().replace(/zh/g,'l').replace(/[sc]h/g,'s').replace(/[td]h/g,'t').replace(/[pb]h/g,'p').replace(/[kg]h/g,'k')
    .replace(/f/g,'p').replace(/b/g,'p').replace(/d/g,'t').replace(/g/g,'k').replace(/[jz]/g,'s').replace(/w/g,'v').replace(/x/g,'ks').replace(/[qc]/g,'k')
    .replace(/[^a-z ]/g,'').replace(/[aeiouh]/g,'');return t.replace(/(.)\1+/g,'$1')}
  function esc(t){return t.replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function show(){var v=norm(q.value).trim();
    try{history.replaceState(null,'',v?'?q='+encodeURIComponent(q.value):location.pathname)}catch(e){}
    if(!v){res.innerHTML='';return}
    var words=v.split(/\s+/);
    var sk=words.map(lsk).filter(function(w){return w.length>=2});
    var hits=idx.filter(function(r){var h=norm(r.t+' '+r.s+' '+r.x);r._e=words.every(function(w){return h.indexOf(w)>=0});
      if(r._e)return true;if(!sk.length||sk.length<words.length)return false;
      var hs=((r.r||'')+lsk(r.x+' '+r.u.replace(/[\/-]/g,' '))).replace(/ /g,'');return sk.every(function(w){return hs.indexOf(w)>=0})});
    hits.sort(function(a,b){return ((a._e?0:2)+(a.k==='b'?0:1))-((b._e?0:2)+(b.k==='b'?0:1))});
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
  var body=document.body,mode=get('sc-mode','paper'),fs=get('sc-fs',innerWidth<640?16:18);
  function setMode(m){body.classList.remove('paper','sepia','night');body.classList.add(m);set('sc-mode',m);
    document.querySelectorAll('#mode button').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.m===m)})}
  function setFs(v){fs=Math.min(30,Math.max(14,v));document.documentElement.style.setProperty('--fs',fs+'px');set('sc-fs',fs);var fv=document.getElementById('fsv');if(fv)fv.textContent=fs}
  if(get('sc-flow','page')==='page')body.classList.add('paged');
  setMode(mode);setFs(fs);
  document.querySelectorAll('#mode button').forEach(function(b){b.onclick=function(){setMode(b.dataset.m)}});
  document.querySelectorAll('[data-z]').forEach(function(b){b.onclick=function(){setFs(fs+2*(+b.dataset.z))}});
  // pinch with two fingers on the page: letters grow / shrink (saved like the Aa buttons)
  (function(){var d0=0,f0=fs,live=fs,tip=null,ht;
    function dist(t){return Math.hypot(t[0].clientX-t[1].clientX,t[0].clientY-t[1].clientY)}
    document.addEventListener('touchstart',function(e){if(e.touches.length===2&&e.target.closest('#text')){d0=dist(e.touches);f0=fs;live=fs;window.scPinch=Date.now();
      if(!tip){tip=document.createElement('div');tip.className='zoomtip';document.body.appendChild(tip)}}},{passive:true});
    document.addEventListener('touchmove',function(e){if(!d0||e.touches.length!==2)return;e.preventDefault();window.scPinch=Date.now();
      live=Math.min(30,Math.max(14,f0*dist(e.touches)/d0));document.documentElement.style.setProperty('--fs',live.toFixed(1)+'px');
      tip.textContent='எழுத்து அளவு '+Math.round(live);tip.classList.add('on');clearTimeout(ht)},{passive:false});
    document.addEventListener('touchend',function(e){if(!d0||e.touches.length>1)return;d0=0;window.scPinch=Date.now();setFs(Math.round(live));
      ht=setTimeout(function(){tip&&tip.classList.remove('on')},700)},{passive:true});
  })();
  var key=text.dataset.key,bar=document.getElementById('pbar'),saved=prog[key];
  function maxY(){return Math.min(document.documentElement.scrollHeight,text.offsetTop+text.offsetHeight)-innerHeight}
  window.scMaxY=maxY;
  if(saved&&saved.y&&saved.p<0.98&&!body.classList.contains('paged'))window.scrollTo(0,saved.y*maxY());
  var tmr;
  function onScroll(){if(body.classList.contains('paged'))return;var max=maxY(),p=max>0?Math.min(1,scrollY/max):1;bar.style.width=(p*100)+'%';
    clearTimeout(tmr);tmr=setTimeout(function(){var all=get('sc-progress',{});if(p<0.01&&!all[key])return;all[key]={p:p,y:p,t:Date.now()};set('sc-progress',all)},400)}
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
    var sx,sy,lastTouch=0;
    a.addEventListener('touchstart',function(ev){lastTouch=Date.now();var t=ev.touches[0];sx=t.clientX;sy=t.clientY;clearTimeout(timer);timer=setTimeout(function(){suppress=true;show(a);if(navigator.vibrate)navigator.vibrate(15)},550)},{passive:true});
    a.addEventListener('touchmove',function(ev){var t=ev.touches[0];if(Math.abs(t.clientX-sx)>10||Math.abs(t.clientY-sy)>10)clearTimeout(timer)},{passive:true});
    a.addEventListener('touchend',function(){clearTimeout(timer)});
    a.addEventListener('contextmenu',function(ev){if(suppress||cur||Date.now()-lastTouch<2000){ev.preventDefault();if(!cur){clearTimeout(timer);suppress=true;show(a);if(navigator.vibrate)navigator.vibrate(15)}}});
    a.addEventListener('click',function(ev){if(suppress){ev.preventDefault();suppress=false}});
  });
  document.addEventListener('touchstart',function(ev){if(pop&&cur&&!pop.contains(ev.target)&&!cur.contains(ev.target))hide()},{passive:true});
  document.addEventListener('keydown',function(ev){if(ev.key==='Escape')hide()});
  addEventListener('scroll',function(){if(cur&&innerWidth>=700)hide()},{passive:true});
})();

// Kindle-style extras: install/offline, reading settings, time left, keys, read aloud, library
(function(){
  var BASE=document.body.dataset.base||'';
  function get(k,d){try{var v=localStorage.getItem(k);return v===null?d:JSON.parse(v)}catch(e){return d}}
  function set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
  var root=document.documentElement;
  if('serviceWorker' in navigator)addEventListener('load',function(){navigator.serviceWorker.register(BASE+'/sw.js').catch(function(){})});

  // save to my library
  var saved=get('sc-saved',[]);
  document.querySelectorAll('[data-save]').forEach(function(b){var s=b.dataset.save,l=b.querySelector('span');
    function paint(){var on=saved.indexOf(s)>=0;b.classList.toggle('on',on);if(l)l.textContent=on?'நூலகத்தில் ✓':'நூலகம்'}
    paint();b.onclick=function(){saved=get('sc-saved',[]);var i=saved.indexOf(s);if(i>=0)saved.splice(i,1);else saved.unshift(s);set('sc-saved',saved);paint()}});

  // save every chapter for reading without internet
  document.querySelectorAll('[data-offline]').forEach(function(b){var l=b.querySelector('span');
    if(!('caches' in window)){b.hidden=true;return}
    var urls=JSON.parse(b.dataset.offline),k='sc-off-'+urls[0];
    if(get(k,0))l.textContent='சேமித்தது ✓';
    b.onclick=function(){var done=0;b.disabled=true;
      caches.open('sc-books').then(function(c){return Promise.all(urls.map(function(u){return fetch(u).then(function(r){if(!r.ok)throw 0;return c.put(u,r)}).then(function(){done++;l.textContent=done+'/'+urls.length})}))})
      .then(function(){set(k,1);l.textContent='சேமித்தது ✓'})
      .catch(function(){l.textContent='மீண்டும் முயலுங்கள்'})
      .then(function(){b.disabled=false})}});

  // library page
  var ml=document.getElementById('mylib');
  if(ml){var prog=get('sc-progress',{}),by={};
    Object.keys(prog).forEach(function(k){var p=k.split('/'),s=p[0];by[s]=by[s]||{done:0,last:null,t:0};
      if(prog[k].p>0.9)by[s].done++;if(prog[k].t>by[s].t){by[s].t=prog[k].t;by[s].last=k}});
    fetch(BASE+'/assets/books.json').then(function(r){return r.json()}).then(function(B){
      var list=get('sc-saved',[]).slice();Object.keys(by).sort(function(a,b){return by[b].t-by[a].t}).forEach(function(s){if(list.indexOf(s)<0)list.push(s)});
      list=list.filter(function(s){return B[s]});
      if(!list.length){ml.innerHTML='<p class="empty">இன்னும் எதுவும் இல்லை. ஒரு நூலைத் திறந்து “நூலகத்தில் சேர்” அழுத்துங்கள், அல்லது படிக்கத் தொடங்குங்கள் — இங்கே தானாக வரும்.</p>';return}
      ml.innerHTML=list.map(function(s){var b=B[s],g=by[s],pc=g?Math.round(100*g.done/b.n):0;
        var href=BASE+'/books/'+(g&&g.last?g.last:s)+'/';
        return '<a class="lb" href="'+href+'"><span class="cv">'+b.c+'</span><b>'+b.t.replace(/</g,'&lt;')+'</b><small>'+(g?(g.done+' / '+b.n+' அத்தியாயங்கள் படித்தது · தொடர →'):'இன்னும் தொடங்கவில்லை')+'</small><i style="width:'+pc+'%"></i></a>'}).join('')});
  }

  var text=document.getElementById('text');if(!text)return;
  // Aa panel
  var aa=document.getElementById('aa'),panel=document.getElementById('panel');
  if(aa&&panel){aa.onclick=function(e){e.stopPropagation();panel.hidden=!panel.hidden;aa.setAttribute('aria-expanded',!panel.hidden)};
    panel.onclick=function(e){e.stopPropagation()};document.addEventListener('click',function(){panel.hidden=true;aa.setAttribute('aria-expanded','false')})}
  function pick(id,attr,key,def,apply){var v=get(key,def),bs=document.querySelectorAll('#'+id+' button');
    function go(x){v=x;set(key,x);apply(x);bs.forEach(function(b){b.setAttribute('aria-pressed',b.dataset[attr]==x)})}
    bs.forEach(function(b){b.onclick=function(){go(b.dataset[attr])}});go(v)}
  pick('lh','l','sc-lh','1.75',function(x){root.style.setProperty('--lh',x)});
  pick('ff','f','sc-ff','serif',function(x){root.style.setProperty('--ff',x==='sans'?"'Noto Sans Tamil',sans-serif":"'Noto Serif Tamil',serif")});

  // minutes left in this chapter
  var words=(text.innerText||'').split(/\s+/).length,left=document.getElementById('left');
  function tl(){if(!left)return;var max=window.scMaxY?scMaxY():root.scrollHeight-innerHeight,p=window.scPaged?scPaged.p():max>0?Math.min(1,scrollY/max):1,m=Math.ceil(words*(1-p)/120);
    left.textContent=p>0.98?' · முடிந்தது':' · '+m+' நிமி. மீதம்'}
  addEventListener('scroll',tl,{passive:true});addEventListener('scpage',tl);tl();

  // keyboard: ← / → for previous / next chapter
  addEventListener('keydown',function(e){if(e.altKey||e.ctrlKey||e.metaKey||/INPUT|TEXTAREA/.test(e.target.tagName))return;
    var to=e.key==='ArrowRight'?document.querySelector('a.pn.nx'):e.key==='ArrowLeft'?document.querySelector('a.pn:not(.nx)'):null;
    if(to)location.href=to.href});

  // keep the screen on while reading
  var wl=null;function lock(){if('wakeLock' in navigator&&document.visibilityState==='visible')navigator.wakeLock.request('screen').then(function(l){wl=l}).catch(function(){})}
  lock();document.addEventListener('visibilitychange',lock);

  // read aloud
  var tts=document.getElementById('tts');
  if(tts){if(!('speechSynthesis' in window)){tts.hidden=true;return}
    var ss=speechSynthesis,on=false,paras=[].slice.call(text.querySelectorAll('p')),i=0,cur=null;
    function voice(){var v=ss.getVoices();return v.filter(function(x){return /^ta/i.test(x.lang)})[0]}
    function stop(){on=false;ss.cancel();if(cur)cur.classList.remove('speak');tts.textContent='🔊';tts.classList.remove('on')}
    function say(){if(!on||i>=paras.length){stop();return}
      if(cur)cur.classList.remove('speak');cur=paras[i];cur.classList.add('speak');
      if(window.scPaged)scPaged.show(cur);else{var r=cur.getBoundingClientRect();if(r.top<70||r.bottom>innerHeight)scrollTo({top:scrollY+r.top-90,behavior:'smooth'})}
      var u=new SpeechSynthesisUtterance(cur.textContent),v=voice();u.lang='ta-IN';if(v)u.voice=v;u.rate=0.95;
      u.onend=function(){i++;say()};u.onerror=function(){};ss.speak(u)}
    tts.onclick=function(){if(on){stop();return}
      if(!voice()&&ss.getVoices().length){alert('இந்தச் சாதனத்தில் தமிழ் குரல் இல்லை. Android: Settings → Text-to-speech → Google → Tamil குரலை நிறுவுங்கள். iPhone: Settings → Accessibility → Spoken Content → Voices → Tamil.');}
      i=paras.findIndex(function(p){return p.getBoundingClientRect().bottom>80});if(i<0)i=0;
      on=true;tts.textContent='⏸';tts.classList.add('on');say()};
    addEventListener('pagehide',stop)}
})();

// Account: Google login, sync across devices, ratings & reviews, chapter comments
(function(){
  var B=document.body,BASE=B.dataset.base||'',API=B.dataset.api||'';
  if(!API)return;
  function get(k,d){try{var v=localStorage.getItem(k);return v===null?d:JSON.parse(v)}catch(e){return d}}
  function set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
  function esc(t){return String(t==null?'':t).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
  function ago(t){var s=(Date.now()-t)/1000;if(s<60)return 'இப்போது';if(s<3600)return Math.floor(s/60)+' நிமி. முன்';if(s<86400)return Math.floor(s/3600)+' மணி முன்';if(s<2592000)return Math.floor(s/86400)+' நாள் முன்';var d=new Date(t);return d.getDate()+'/'+(d.getMonth()+1)+'/'+d.getFullYear()}
  var token=get('sc-token',null),me=get('sc-user',null);
  // home page sign-in box: when already signed in, greet instead of asking to sign in again
  (function(){var j=document.querySelector('.join');if(!j||!token||!me)return;
    j.querySelector('.jic').innerHTML=av(me,'av jav');
    j.querySelector('b').textContent='வணக்கம், '+(me.name||'')+'!';
    j.querySelector('p').textContent='நீங்கள் உள்நுழைந்துள்ளீர்கள். படித்த இடமும் உங்கள் நூலகமும் எல்லா சாதனங்களிலும் ஒன்றாகச் சேமிக்கப்படுகின்றன.';
    var a=j.querySelector('.btn');a.firstChild.textContent='என் நூலகம் ';})();
  function api(path,opt){opt=opt||{};var h={'content-type':'application/json'};if(token)h.authorization='Bearer '+token;
    return fetch(API+path,{method:opt.method||'GET',headers:h,body:opt.body?JSON.stringify(opt.body):undefined,keepalive:!!opt.keepalive})
      .then(function(r){return r.json().then(function(j){if(r.status===401&&token&&path!=='/auth/google'){logoutLocal()}if(!r.ok)throw j;return j})})}
  function av(u,cls){return u&&u.pic?'<img class="'+(cls||'av')+'" src="'+esc(u.pic)+'" alt="" referrerpolicy="no-referrer">':'<span class="'+(cls||'av')+' ph">'+esc((u&&u.name||'?').charAt(0))+'</span>'}

  // ---- Google button ----
  var cid=null,gisWait=[];
  function gis(cb){if(window.google&&google.accounts&&cid)return cb();gisWait.push(cb);if(gisWait.length>1)return;
    fetch(API+'/config').then(function(r){return r.json()}).then(function(c){cid=c.googleClientId;if(!cid)return;
      var sc=document.createElement('script');sc.src='https://accounts.google.com/gsi/client';sc.async=true;sc.onload=function(){
        google.accounts.id.initialize({client_id:cid,callback:onCred,ux_mode:'popup',auto_select:false});gisWait.forEach(function(f){f()});gisWait=[]};document.head.appendChild(sc)}).catch(function(){})}
  var G='<svg viewBox="0 0 48 48" width="22" height="22" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.6 5.4 2.7 13.3l7.9 6.1C12.5 13.6 17.8 9.5 24 9.5z"/><path fill="#4285F4" d="M46.1 24.6c0-1.6-.1-3.1-.4-4.6H24v9h12.4c-.5 2.9-2.2 5.3-4.6 6.9l7.4 5.7c4.3-4 6.9-9.9 6.9-17z"/><path fill="#FBBC05" d="M10.6 28.6c-.5-1.4-.8-3-.8-4.6s.3-3.2.8-4.6l-7.9-6.1C1 16.6 0 20.2 0 24s1 7.4 2.7 10.7l7.9-6.1z"/><path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.4-5.7c-2.1 1.4-4.8 2.3-8.5 2.3-6.2 0-11.5-4.1-13.4-9.8l-7.9 6.1C6.6 42.6 14.6 48 24 48z"/></svg>';
  var tc=null;
  function signIn(btn){gis(function(){
      if(!tc)tc=google.accounts.oauth2.initTokenClient({client_id:cid,scope:'openid profile',prompt:'select_account',callback:function(r){
        if(!r||!r.access_token){if(btn)btn.disabled=false;return}
        api('/auth/google',{method:'POST',body:{access_token:r.access_token}}).then(function(j){token=j.token;me=j.user;set('sc-token',token);set('sc-user',me);return sync(true)})
          .then(function(){location.reload()}).catch(function(e){if(btn)btn.disabled=false;alert('உள்நுழைய முடியவில்லை: '+(e&&e.error||'பிணையப் பிழை'))})},
        error_callback:function(){if(btn)btn.disabled=false}});
      tc.requestAccessToken()})}
  function loginBtn(el,note){if(!el)return;el.innerHTML='<div class="lgn"><p>'+(note||'Google கணக்கு மூலம் உள்நுழையுங்கள்')+'</p><button type="button" class="gbtn">'+G+'<span>Google மூலம் உள்நுழை</span></button></div>';
    var b=el.querySelector('.gbtn');b.onclick=function(){signIn(b)};gis(function(){})}
  function onCred(r){api('/auth/google',{method:'POST',body:{credential:r.credential}}).then(function(j){token=j.token;me=j.user;set('sc-token',token);set('sc-user',me);
      return sync(true)}).then(function(){location.reload()}).catch(function(e){alert('உள்நுழைய முடியவில்லை: '+(e&&e.error||'பிணையப் பிழை'))})}
  function logoutLocal(){token=null;me=null;try{localStorage.removeItem('sc-token');localStorage.removeItem('sc-user')}catch(e){}}

  // ---- sync ----
  var PK=['sc-mode','sc-fs','sc-lh','sc-ff','sc-flow'];
  function prefsNow(){var p={saved:get('sc-saved',[]),removed:get('sc-removed',[])};PK.forEach(function(k){var v=get(k,null);if(v!==null)p[k]=v});return p}
  var syncing=null;
  function sync(first,keep){if(!token)return Promise.resolve();
    var body={progress:get('sc-progress',{}),prefs:prefsNow(),prefsT:get('sc-prefsT',0)};
    return api('/sync',{method:'POST',body:body,keepalive:keep}).then(function(st){
      var loc=get('sc-progress',{}),jump=null,key=document.getElementById('text')&&document.getElementById('text').dataset.key;
      Object.keys(st.progress).forEach(function(k){var s=st.progress[k];if(!loc[k]||s.t>loc[k].t){if(k===key&&first&&loc[k]&&s.p>loc[k].p+0.02)jump=s.p;if(k===key&&first&&!loc[k])jump=s.p;loc[k]=s}});
      set('sc-progress',loc);
      var pf=st.prefs||{};if(pf.saved)set('sc-saved',pf.saved);set('sc-removed',[]);
      var changed=false;PK.forEach(function(k){if(pf[k]!=null&&JSON.stringify(pf[k])!==JSON.stringify(get(k,null))){set(k,pf[k]);changed=true}});
      set('sc-prefsT',st.prefsT||0);
      if(jump&&jump>0.02&&jump<0.98&&window.scPaged)scPaged.to(jump);else if(jump&&jump>0.02&&jump<0.98&&window.scMaxY&&scrollY<innerHeight)scrollTo(0,jump*scMaxY());
      if(changed&&first&&key){applyPrefs(pf)}
    })}
  function applyPrefs(pf){var r=document.documentElement;if(pf['sc-fs'])r.style.setProperty('--fs',pf['sc-fs']+'px');if(pf['sc-lh'])r.style.setProperty('--lh',pf['sc-lh']);
    if(pf['sc-ff'])r.style.setProperty('--ff',pf['sc-ff']==='sans'?"'Noto Sans Tamil',sans-serif":"'Noto Serif Tamil',serif");
    if(pf['sc-mode']){B.classList.remove('paper','sepia','night');B.classList.add(pf['sc-mode'])}}
  // note what changed so the newer copy wins on the other device
  document.addEventListener('click',function(e){var t=e.target.closest&&e.target.closest('#panel button,[data-save]');if(!t)return;
    setTimeout(function(){if(t.dataset.save){var s=t.dataset.save,sv=get('sc-saved',[]),rm=get('sc-removed',[]);
        if(sv.indexOf(s)<0){if(rm.indexOf(s)<0)rm.push(s)}else rm=rm.filter(function(x){return x!==s});set('sc-removed',rm)}
      set('sc-prefsT',Date.now());later()},0)});
  var lt=null;function later(){if(!token)return;clearTimeout(lt);lt=setTimeout(function(){sync(false)},4000)}
  if(token){sync(true).catch(function(){});
    if(document.getElementById('text')){var last=JSON.stringify(get('sc-progress',{}));
      setInterval(function(){var n=JSON.stringify(get('sc-progress',{}));if(n!==last){last=n;sync(false).catch(function(){})}},45000);
      document.addEventListener('visibilitychange',function(){if(document.visibilityState==='hidden')sync(false,true).catch(function(){})})}}

  // ---- sign-in chip on every page's top bar + Google one-tap on the home page ----
  var whoA=document.getElementById('who');if(whoA&&token&&me)whoA.innerHTML=av(me,'av sm');
  window.scA={api:api,av:av,esc:esc,loginBtn:loginBtn,token:token,me:me,out:logoutLocal};
  if(!token&&location.pathname.replace(BASE,'').replace(/index\.html$/,'')==='/'&&Date.now()-get('sc-onetap',0)>3*86400000){
    setTimeout(function(){gis(function(){set('sc-onetap',Date.now());try{google.accounts.id.prompt()}catch(e){}})},2500)}

  // ---- library page: account box ----
  var ml=document.getElementById('mylib');
  if(ml){var box=document.createElement('div');box.className='acct';ml.parentNode.insertBefore(box,ml);
    if(token&&me){box.remove()}
    else loginBtn(box,'<b>போன் மாறினாலும் படித்த இடத்திலிருந்தே தொடர</b> Google கணக்கு மூலம் உள்நுழையுங்கள். உங்கள் நூலகம், படித்த இடம், அமைப்புகள் எல்லாம் சேமிக்கப்படும்.')}

  // ---- ratings & reviews (book page) ----
  function starsHtml(n){var s='';for(var i=1;i<=5;i++)s+=i<=Math.round(n)?'★':'☆';return s}
  var rv=document.getElementById('reviews');
  if(rv){var slug=rv.dataset.slug,top=document.getElementById('rating');
    function showTop(j){if(top)top.innerHTML=j.n?'<b class="has">★ '+j.avg+'</b><small>'+j.n+' மதிப்பீடுகள்</small>':'<b>☆</b><small>மதிப்பிடுங்கள்</small>'}
    function load(){api('/reviews?slug='+slug).then(function(j){
      showTop(j);
      rv.querySelector('.rvsum').innerHTML=j.n?'<b class="big">'+j.avg+'</b><span class="st">'+starsHtml(j.avg)+'</span><small>'+j.n+' வாசகர்கள் மதிப்பிட்டுள்ளனர்</small>':'<small>இன்னும் மதிப்புரை இல்லை. முதல் மதிப்புரையை நீங்கள் எழுதுங்கள்!</small>';
      var mine=null;
      rv.querySelector('.rvlist').innerHTML=j.list.map(function(r){if(me&&r.uid===me.id)mine=r;
        return '<div class="cmt">'+av(r)+'<div><b>'+esc(r.name)+'</b> <span class="st sm">'+starsHtml(r.stars)+'</span> <small>'+ago(r.t)+'</small>'+(r.body?'<p>'+esc(r.body)+'</p>':'')+
          ((me&&(r.uid===me.id||me.admin))?'<button class="lnk" data-delrv="'+esc(r.uid)+'">நீக்கு</button>':'')+'</div></div>'}).join('');
      rv.querySelectorAll('[data-delrv]').forEach(function(b){b.onclick=function(){if(!confirm('இந்த மதிப்புரையை நீக்கவா?'))return;
        api('/reviews?slug='+slug+'&uid='+encodeURIComponent(b.dataset.delrv),{method:'DELETE'}).then(load)}});
      form(mine)}).catch(function(){rv.querySelector('.rvsum').innerHTML='<small>மதிப்புரைகளை ஏற்ற முடியவில்லை.</small>'})}
    function form(mine){var f=rv.querySelector('.rvform');
      if(!token){loginBtn(f,'மதிப்புரை எழுத உள்நுழையுங்கள்');return}
      var st=mine?mine.stars:0;
      f.innerHTML='<p class="lbl">'+(mine?'உங்கள் மதிப்புரையை மாற்றலாம்':'இந்த நூல் உங்களுக்கு எப்படி இருந்தது?')+'</p><div class="pick">'+[1,2,3,4,5].map(function(i){return '<button type="button" data-s="'+i+'" aria-label="'+i+' நட்சத்திரம்">☆</button>'}).join('')+
        '</div><textarea maxlength="2000" rows="3" placeholder="உங்கள் கருத்தை எழுதுங்கள் (விருப்பம்)"></textarea><button class="btn" id="rvgo">சமர்ப்பி</button>';
      var ta=f.querySelector('textarea');ta.value=mine&&mine.body||'';
      function paint(){f.querySelectorAll('[data-s]').forEach(function(b){b.textContent=+b.dataset.s<=st?'★':'☆';b.classList.toggle('on',+b.dataset.s<=st)})}
      f.querySelectorAll('[data-s]').forEach(function(b){b.onclick=function(){st=+b.dataset.s;paint()}});paint();
      f.querySelector('#rvgo').onclick=function(){if(!st){alert('நட்சத்திரங்களைத் தேர்ந்தெடுங்கள்');return}var g=this;g.disabled=true;
        api('/reviews',{method:'POST',body:{slug:slug,stars:st,body:ta.value}}).then(load).catch(function(e){alert(e&&e.error||'சேமிக்க முடியவில்லை')}).then(function(){g.disabled=false})}}
    var io=new IntersectionObserver(function(es){if(es[0].isIntersecting){io.disconnect();load()}},{rootMargin:'600px'});io.observe(rv);
    if(top)api('/reviews?slug='+slug).then(function(j){showTop(j)}).catch(function(){})}

  // ---- star badges on book cards ----
  var cards=document.querySelectorAll('[data-pv]');
  if(cards.length)fetch(API+'/ratings').then(function(r){return r.json()}).then(function(R){cards.forEach(function(a){var m=a.getAttribute('href').match(/books\/([^/]+)\//);var x=m&&R[m[1]];
    if(x&&x[1]&&!a.querySelector('.rb')){var s=document.createElement('span');s.className='rb';s.textContent='★ '+x[0];a.appendChild(s)}})}).catch(function(){});

  // ---- chapter comments ----
  var cm=document.getElementById('comments');
  if(cm){var cs=cm.dataset.slug,cc=cm.dataset.ch;
    function loadC(){api('/comments?slug='+cs+'&ch='+cc).then(function(j){
      cm.querySelector('h2').textContent='வாசகர் கருத்துகள்'+(j.list.length?' ('+j.list.length+')':'');
      cm.querySelector('.cmlist').innerHTML=j.list.length?j.list.map(function(c){return '<div class="cmt">'+av(c)+'<div><b>'+esc(c.name)+'</b> <small>'+ago(c.t)+'</small><p>'+esc(c.body)+'</p>'+
        ((me&&(c.uid===me.id||me.admin))?'<button class="lnk" data-delc="'+c.id+'">நீக்கு</button>':'')+'</div></div>'}).join(''):'<p class="empty">இந்த அத்தியாயம் பற்றி முதல் கருத்தை நீங்கள் எழுதுங்கள்.</p>';
      cm.querySelectorAll('[data-delc]').forEach(function(b){b.onclick=function(){if(!confirm('இந்தக் கருத்தை நீக்கவா?'))return;api('/comments/'+b.dataset.delc,{method:'DELETE'}).then(loadC)}})}).catch(function(){})}
    var f=cm.querySelector('.cmform');
    if(!token)loginBtn(f,'கருத்து எழுத உள்நுழையுங்கள்');
    else{f.innerHTML='<div class="cmt">'+av(me)+'<div style="flex:1"><textarea maxlength="1500" rows="2" placeholder="இந்த அத்தியாயம் பற்றி உங்கள் கருத்து…"></textarea><button class="btn" id="cmgo">பதிவிடு</button></div></div>';
      f.querySelector('#cmgo').onclick=function(){var ta=f.querySelector('textarea'),g=this;if(!ta.value.trim())return;g.disabled=true;
        api('/comments',{method:'POST',body:{slug:cs,ch:cc,body:ta.value}}).then(function(){ta.value='';loadC()}).catch(function(e){alert(e&&e.error||'பதிவிட முடியவில்லை')}).then(function(){g.disabled=false})}}
    var io2=new IntersectionObserver(function(es){if(es[0].isIntersecting){io2.disconnect();loadC()}},{rootMargin:'800px'});io2.observe(cm)}

  // ---- reader: a selected line can be shared in the community ----
  var tx=document.getElementById('text');
  if(tx){var qb=document.createElement('button'),qt='',qh=null;qb.className='qshare';qb.hidden=true;qb.textContent='✎ சமூகத்தில் பகிர்';document.body.appendChild(qb);
    document.addEventListener('selectionchange',function(){clearTimeout(qh);qh=setTimeout(function(){var s=getSelection(),v=s&&!s.isCollapsed?String(s).trim():'',n=v&&s.anchorNode;
      if(n&&n.nodeType!==1)n=n.parentNode;var ok=v.length>3&&n&&tx.contains(n)&&!n.closest('.cm');if(ok)qt=v.slice(0,600);qb.hidden=!ok},250)});
    qb.addEventListener('click',function(e){e.stopPropagation();var k=tx.dataset.key.split('/');try{sessionStorage.setItem('sc-quote',JSON.stringify({slug:k[0],ch:k[1],q:qt}))}catch(x){}location.href=BASE+'/community/?new=1'})}

  // ---- community feed ----
  var fd=document.getElementById('feed');
  if(fd){var qs=new URLSearchParams(location.search),fs=qs.get('slug'),fp=qs.get('p'),held=qs.get('held'),bk={},L=document.getElementById('fdl'),posts={};
    var HE='<svg viewBox="0 0 24 24"><path d="M12 20.5S3.5 15.3 3.5 9.3A4.6 4.6 0 0 1 12 6.9a4.6 4.6 0 0 1 8.5 2.4c0 6-8.5 11.2-8.5 11.2z"/></svg>',CO='<svg viewBox="0 0 24 24"><path d="M4 5h16v11H11l-4.5 4V16H4z"/></svg>',SH='<svg viewBox="0 0 24 24"><path d="M12 15V4m0 0L8 8m4-4 4 4M5 13v7h14v-7"/></svg>';
    function need(){var f=document.getElementById('fdnew');f.scrollIntoView({behavior:'smooth',block:'center'});var g=f.querySelector('.gbtn');if(g)g.focus({preventScroll:true})}
    function err(e){alert(e&&e.error||'இணைப்பில் சிக்கல். மீண்டும் முயலுங்கள்.')}
    function card(p){var b=bk[p.slug]||{t:p.slug,a:'',c:''},own=me&&p.uid===me.id,adm=me&&me.admin,u=BASE+'/books/'+esc(p.slug)+'/';posts[p.id]=p;
      return '<article class="po" data-id="'+p.id+'"><header>'+av(p)+'<div><b>'+esc(p.name)+'</b><small>'+ago(p.t)+'</small></div><details class="pm"><summary aria-label="மேலும்">⋯</summary><div>'+
        (own||adm?'<button data-x="del">நீக்கு</button>':'')+(!own?'<button data-x="rep">புகார் செய்</button>':'')+(adm&&!own?'<button data-x="ban">இவரைத் தடு</button>':'')+(adm&&held?'<button data-x="res">சரியானது, வைத்திரு</button>':'')+'</div></details></header>'+
        (p.quote?'<blockquote>'+esc(p.quote)+'</blockquote>':'')+(p.body?'<p class="pb">'+esc(p.body)+'</p>':'')+
        '<a class="pbk" href="'+u+(p.ch?esc(p.ch)+'/':'')+'"><span class="cv">'+b.c+'</span><span><b>'+esc(b.t)+'</b><small>'+esc(b.a)+(p.ch?' · அத்தியாயம் '+esc(p.ch):'')+'</small></span><i>படிக்க ›</i></a>'+
        '<footer><button data-x="like" class="'+(p.mine?'on':'')+'" aria-label="விருப்பம்">'+HE+'<span>'+(p.likes||'')+'</span></button><button data-x="com" aria-label="கருத்துகள்">'+CO+'<span>'+(p.replies||'')+'</span></button><button data-x="sh" aria-label="பகிர்">'+SH+'</button></footer><div class="prs" hidden></div></article>'}
    var more=null;
    function load(before){var q=[];if(fs)q.push('slug='+encodeURIComponent(fs));if(fp)q.push('id='+encodeURIComponent(fp));if(held)q.push('held=1');if(before)q.push('before='+before);
      return api('/feed?'+q.join('&')).then(function(j){if(more)more.remove();if(!before)L.innerHTML='';
        L.insertAdjacentHTML('beforeend',j.list.map(card).join(''));
        if(!before&&!j.list.length)L.innerHTML='<p class="empty">'+(held?'பார்க்க வேண்டிய புகார் எதுவும் இல்லை.':fp?'இந்தப் பதிவு இப்போது இல்லை.':fs?'இந்த நூல் பற்றி இன்னும் பதிவு இல்லை. முதல் பதிவை நீங்கள் எழுதுங்கள்.':'இன்னும் பதிவு இல்லை. முதல் பதிவை நீங்கள் எழுதுங்கள்.')+'</p>';
        if(j.list.length===20){more=document.createElement('button');more.className='btn ghost fdm';more.textContent='மேலும் காட்டு';more.onclick=function(){more.disabled=true;load(j.list[19].id).catch(function(e){more.disabled=false;err(e)})};L.after(more)}
        if(fp&&j.list.length===1)replies(L.querySelector('.po'),true)})}
    function first(){load().catch(function(){L.innerHTML='<p class="empty">பதிவுகளை ஏற்ற முடியவில்லை. இணைய இணைப்பைப் பாருங்கள்.</p>'})}
    function replies(el,open){var d=el.querySelector('.prs'),id=el.dataset.id;if(!open&&!d.hidden){d.hidden=true;return}d.hidden=false;
      return api('/posts/'+id+'/replies').then(function(j){el.querySelector('[data-x=com] span').textContent=j.list.length||'';
        d.innerHTML=j.list.map(function(c){return '<div class="cmt">'+av(c)+'<div><b>'+esc(c.name)+'</b> <small>'+ago(c.t)+'</small><p>'+esc(c.body)+'</p>'+((me&&(c.uid===me.id||me.admin))?'<button class="lnk" data-dr="'+c.id+'">நீக்கு</button>':'')+'</div></div>'}).join('')+
          (token?'<form class="prf"><input maxlength="600" placeholder="கருத்து எழுதுங்கள்…" aria-label="கருத்து"><button class="btn">அனுப்பு</button></form>':'<p class="empty">கருத்து எழுத உள்நுழையுங்கள்.</p>');
        var f=d.querySelector('form');if(f)f.onsubmit=function(e){e.preventDefault();var i=f.querySelector('input'),b=f.querySelector('button');if(!i.value.trim())return;b.disabled=true;
          api('/posts/'+id+'/replies',{method:'POST',body:{body:i.value}}).then(function(){return replies(el,true)}).catch(function(x){b.disabled=false;err(x)})};
        d.querySelectorAll('[data-dr]').forEach(function(b){b.onclick=function(){if(confirm('இந்தக் கருத்தை நீக்கவா?'))api('/replies/'+b.dataset.dr,{method:'DELETE'}).then(function(){replies(el,true)}).catch(err)}})}).catch(err)}
    L.addEventListener('click',function(e){var b=e.target.closest('[data-x]');if(!b)return;var el=b.closest('.po'),p=posts[el.dataset.id],x=b.dataset.x,m=b.closest('details');if(m)m.open=false;
      if(x==='com'){replies(el);return}
      if(x==='sh'){var u=location.origin+BASE+'/community/?p='+p.id,s=(p.quote?'“'+p.quote.slice(0,160)+'” – ':'')+((bk[p.slug]||{}).t||'');
        if(navigator.share)navigator.share({text:s,url:u}).catch(function(){});else window.open('https://wa.me/?text='+encodeURIComponent(s+' '+u),'_blank','noopener');return}
      if(!token){need();return}
      if(x==='like'){var on=!p.mine;p.mine=on;p.likes+=on?1:-1;function pt(){b.classList.toggle('on',!!p.mine);b.querySelector('span').textContent=p.likes||''}pt();
        api('/posts/'+p.id+'/like',{method:'POST',body:{on:on}}).catch(function(z){p.mine=!on;p.likes+=on?-1:1;pt();err(z)})}
      if(x==='del'&&confirm('இந்தப் பதிவை நீக்கவா?'))api('/posts/'+p.id,{method:'DELETE'}).then(function(){el.remove()}).catch(err);
      if(x==='rep'&&confirm('இந்தப் பதிவு தவறானது என்று புகார் செய்யவா?'))api('/posts/'+p.id+'/report',{method:'POST',body:{}}).then(function(){alert('நன்றி. நாங்கள் பார்க்கிறோம்.')}).catch(err);
      if(x==='ban'&&confirm(p.name+' எழுதிய எல்லாவற்றையும் மறைத்து, இனி எழுதவிடாமல் தடுக்கவா?'))api('/ban',{method:'POST',body:{uid:p.uid}}).then(first).catch(err);
      if(x==='res')api('/posts/'+p.id+'/restore',{method:'POST',body:{}}).then(function(){el.remove()}).catch(err)});
    document.addEventListener('click',function(e){L.querySelectorAll('details[open]').forEach(function(d){if(!d.contains(e.target))d.open=false})});
    function compose(){var N=document.getElementById('fdnew'),dq=null,sel=null;try{dq=JSON.parse(sessionStorage.getItem('sc-quote'))}catch(x){}
      if(!token){loginBtn(N,dq&&qs.get('new')?'நீங்கள் தேர்ந்தெடுத்த வரியைப் பகிர உள்நுழையுங்கள்':'பதிவு எழுத உள்நுழையுங்கள்');N.className='fdc';return}
      N.className='fdc';N.innerHTML='<button type="button" class="fdo">'+av(me)+'<span>நீங்கள் படித்ததில் பிடித்தது என்ன?</span></button><form hidden><div class="fbk"><input type="search" placeholder="எந்த நூல்? பெயரை எழுதுங்கள்…" autocomplete="off" aria-label="நூல்"><div class="fbl"></div><div class="fbs" hidden></div></div>'+
        '<textarea class="fq" rows="3" maxlength="600" placeholder="நூலில் பிடித்த வரி (விருப்பம்)"></textarea><textarea class="ft2" rows="3" maxlength="1000" placeholder="உங்கள் கருத்து… இந்த நூலின் சிறப்பு என்ன?"></textarea><div class="fbt"><button type="button" class="btn ghost">வேண்டாம்</button><button class="btn">பதிவிடு</button></div></form>';
      var o=N.querySelector('.fdo'),f=N.querySelector('form'),i=f.querySelector('input'),l=f.querySelector('.fbl'),s=f.querySelector('.fbs'),q=f.querySelector('.fq'),t=f.querySelector('.ft2'),ch=null;
      function pick(k,c){sel=k;ch=c||null;var b=bk[k];i.hidden=!!b;l.innerHTML='';s.hidden=!b;if(b){s.innerHTML='<span class="cv">'+b.c+'</span><b>'+esc(b.t)+(ch?' · அத். '+esc(ch):'')+'</b><button type="button" class="lnk">மாற்று</button>';s.querySelector('button').onclick=function(){pick(null);i.value='';i.focus()}}}
      function open(){o.hidden=true;f.hidden=false}
      function shut(){o.hidden=false;f.hidden=true;q.value=t.value='';pick(fs&&bk[fs]?fs:null);try{sessionStorage.removeItem('sc-quote')}catch(x){}}
      o.onclick=function(){open();(sel?t:i).focus()};f.querySelector('.fbt .ghost').onclick=shut;
      i.oninput=function(){var v=i.value.trim().toLowerCase();if(!v){l.innerHTML='';return}
        l.innerHTML=Object.keys(bk).filter(function(k){return bk[k].t.toLowerCase().indexOf(v)>=0||k.replace(/-/g,' ').indexOf(v)>=0}).slice(0,6).map(function(k){return '<button type="button" data-k="'+esc(k)+'"><span class="cv">'+bk[k].c+'</span><span><b>'+esc(bk[k].t)+'</b><small>'+esc(bk[k].a)+'</small></span></button>'}).join('')||'<p class="empty">இந்தப் பெயரில் நூல் இல்லை.</p>'};
      l.onclick=function(e){var b=e.target.closest('[data-k]');if(b){pick(b.dataset.k);t.focus()}};
      pick(fs&&bk[fs]?fs:null);
      if(dq&&qs.get('new')){pick(dq.slug,dq.ch);q.value=dq.q||'';open()}
      f.onsubmit=function(e){e.preventDefault();if(!sel){alert('எந்த நூல் என்று தேர்ந்தெடுங்கள்.');i.focus();return}if(!q.value.trim()&&!t.value.trim()){t.focus();return}
        var g=f.querySelector('.fbt .btn:not(.ghost)');g.disabled=true;
        api('/posts',{method:'POST',body:{slug:sel,ch:ch,quote:q.value,body:t.value}}).then(function(){shut();if(qs.get('new'))history.replaceState(null,'',location.pathname);return load()}).catch(err).then(function(){g.disabled=false})}}
    fetch(BASE+'/assets/books.json').then(function(r){return r.json()}).catch(function(){return {}}).then(function(j){bk=j;
      var F=document.getElementById('fdf');if(fs||fp||held)F.innerHTML='<p class="fdh"><b>'+(held?'புகார் வந்த பதிவுகள்':fs?esc((bk[fs]||{}).t||fs):'ஒரு பதிவு')+'</b><a href="'+BASE+'/community/">எல்லாப் பதிவுகளும் ›</a></p>';
      if(token&&!held)api('/me').then(function(r){me=r.user;set('sc-user',me);if(me.admin&&!fs&&!fp)F.innerHTML='<p class="fdh"><a href="'+BASE+'/community/?held=1">புகார் வந்த பதிவுகள் ›</a></p>';first()}).catch(first);else first();
      compose()})}
})();

// Kindle-style pages: the chapter is laid out in screen-sized pages that turn sideways
// (swipe, tap the left / right side, or the arrow keys). "உருட்டு" in the Aa panel brings back scrolling.
(function(){
  function get(k,d){try{var v=localStorage.getItem(k);return v===null?d:JSON.parse(v)}catch(e){return d}}
  function set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
  var text=document.getElementById('text');if(!text)return;
  var body=document.body,KEY=text.dataset.key,flowBs=document.querySelectorAll('#flow button');
  flowBs.forEach(function(b){b.setAttribute('aria-pressed',(get('sc-flow','page')==='page')===(b.dataset.w==='page'));
    b.onclick=function(){set('sc-flow',b.dataset.w);location.reload()}});
  if(!body.classList.contains('paged'))return;
  var cm=document.getElementById('comments');if(cm)text.appendChild(cm);   // comments become the last pages
  var end=document.createElement('span');end.className='pgend';text.appendChild(end);
  var hdr=document.querySelector('.rbar'),foot=document.createElement('div');foot.className='pgfoot';document.body.appendChild(foot);
  var page=0,n=1,step=1;
  function layout(keep){var f=n>1?page/(n-1):0;
    step=text.clientWidth;text.style.columnWidth=(step-40)+'px';
    var tr=text.getBoundingClientRect(),mx=0,el=end.previousElementSibling;   // last page = the furthest column with something in it
    while(el&&!(el.innerText||'').trim())el=el.previousElementSibling;
    if(el){var last=el;while(last.lastElementChild&&(last.lastElementChild.innerText||'').trim())last=last.lastElementChild;
      [].forEach.call(last.getClientRects(),function(r){if(r.height>2)mx=Math.max(mx,r.left)})}
    n=Math.max(1,Math.floor((mx-tr.left+text.scrollLeft+1)/step)+1);
    if(keep)page=Math.round(f*(n-1));show()}
  function show(){page=Math.max(0,Math.min(n-1,page));var pn=document.getElementById('panel');if(!pn||pn.hidden)body.classList.remove('ui');text.scrollLeft=page*step;
    foot.textContent='பக்கம் '+(page+1)+' / '+n;var bar=document.getElementById('pbar');if(bar)bar.style.width=(n>1?page/(n-1)*100:100)+'%';
    dispatchEvent(new Event('scpage'));save()}
  var st;function save(){clearTimeout(st);st=setTimeout(function(){var all=get('sc-progress',{}),p=n>1?page/(n-1):1;
    if(p<0.01&&!all[KEY])return;all[KEY]={p:p,y:p,t:Date.now()};set('sc-progress',all)},300)}
  function next(){if(page<n-1){page++;show()}else{var a=document.querySelector('a.pn.nx');if(a)location.href=a.href}}
  function prev(){if(page>0){page--;show()}else{var a=document.querySelector('a.pn:not(.nx)');if(a)location.href=a.href+'#last'}}
  window.scPaged={p:function(){return n>1?page/(n-1):1},to:function(f){page=Math.round(f*(n-1));show()},
    show:function(el){var p=Math.floor((el.offsetLeft+4)/step);if(p!==page){page=p;show()}}};
  // turning
  // full screen: the bar on top hides while reading; tap the middle of the page to show it (like Kindle)
  function ui(on){body.classList.toggle('ui',on)}
  function full(){var d=document.documentElement;if(document.fullscreenEnabled&&!document.fullscreenElement&&d.requestFullscreen)d.requestFullscreen({navigationUI:'hide'}).catch(function(){})}
  text.addEventListener('click',function(e){if(e.target.closest('a,button,input,textarea,select,.cm'))return;if(Date.now()-(window.scPinch||0)<600)return;full();
    var x=e.clientX/innerWidth;if(x<0.3)prev();else if(x>0.7)next();else ui(!body.classList.contains('ui'))});
  document.addEventListener('click',function(e){if(body.classList.contains('ui')&&!e.target.closest('.rbar,#text'))ui(false)});
  var sx=0,sy=0,t0=0;
  text.addEventListener('touchstart',function(e){var t=e.touches[0];sx=t.clientX;sy=t.clientY;t0=Date.now()},{passive:true});
  text.addEventListener('touchend',function(e){var t=e.changedTouches[0],dx=t.clientX-sx,dy=t.clientY-sy;if(Date.now()-(window.scPinch||0)<600||e.touches.length)return;
    if(Math.abs(dx)>45&&Math.abs(dx)>Math.abs(dy)*1.3&&Date.now()-t0<800){full();dx<0?next():prev()}},{passive:true});
  addEventListener('keydown',function(e){if(e.altKey||e.ctrlKey||e.metaKey||/INPUT|TEXTAREA/.test(e.target.tagName))return;
    if(e.key==='ArrowRight'||e.key==='PageDown'||e.key===' '){e.preventDefault();e.stopImmediatePropagation();next()}
    else if(e.key==='ArrowLeft'||e.key==='PageUp'){e.preventDefault();e.stopImmediatePropagation();prev()}},true);
  // first layout, then again once fonts are in; keep the place when the size or settings change
  var saved=get('sc-progress',{})[KEY];
  layout(false);
  if(location.hash==='#last'){page=n-1;show()}else if(saved&&saved.p>0.01&&saved.p<0.98){page=Math.round(saved.p*(n-1));show()}
  var f0=n>1?page/(n-1):0;
  if(document.fonts&&document.fonts.ready)document.fonts.ready.then(function(){var keep=page;layout(true)});
  var rt;function re(){clearTimeout(rt);rt=setTimeout(function(){layout(true)},150)}
  addEventListener('resize',re);new MutationObserver(re).observe(document.documentElement,{attributes:true,attributeFilter:['style','class']});
  new MutationObserver(function(){if(end.nextSibling)text.appendChild(end);re()}).observe(text,{childList:true,subtree:true});
})();
// white / dark theme
(function(){var b=document.getElementById('theme');if(!b)return;
  b.addEventListener('click',function(){var on=document.documentElement.classList.toggle('dark');
    try{localStorage.setItem('sc-theme',JSON.stringify(on?'dark':'light'))}catch(e){}
    var m=document.querySelector('meta[name=theme-color]');if(m)m.content=on?'#0f0f0f':'#ffffff'})})();
// book page: a long introduction is folded to a few lines
(function(){var a=document.querySelector('.bkcard .about');if(!a)return;a.classList.add('fold');
  if(a.scrollHeight<a.clientHeight+30){a.classList.remove('fold');return}
  var b=document.createElement('button');b.className='mr';b.textContent='மேலும் ⌄';b.onclick=function(){b.textContent=a.classList.toggle('fold')?'மேலும் ⌄':'சுருக்கு ⌃'};a.after(b)})();
// the site in Tamil or English: the அ A button switches; assets/en.js puts the English words in place
(function(){var en=false;try{en=JSON.parse(localStorage.getItem('sc-lang'))==='en'}catch(e){}
  var b=document.getElementById('lang');if(b)b.onclick=function(){try{localStorage.setItem('sc-lang',JSON.stringify(en?'ta':'en'))}catch(e){}location.reload()};
  if(!en)return;var me=document.querySelector('script[src*="/assets/app.js"]'),s=document.createElement('script');
  s.src=me.src.replace('app.js','en.js');s.onerror=function(){document.documentElement.classList.add('ok')};document.head.appendChild(s)})();
