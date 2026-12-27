// Account and settings page
// (app.js, which holds the account, runs after this file, so wait for the page)
addEventListener('DOMContentLoaded',function(){
  var A=window.scA||{},B=document.body.dataset.base||'',$=function(i){return document.getElementById(i)};
  function get(k,d){try{var v=localStorage.getItem(k);return v===null?d:JSON.parse(v)}catch(e){return d}}
  function set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
  function changed(){set('sc-prefsT',Date.now())}   // reading settings: the newer copy wins on the reader's other devices

  // who is signed in
  var ac=$('meac');
  if(A.token&&A.me){ac.innerHTML='<button type="button" class="mac" id="mout">'+A.av(A.me)+'<span><b>'+A.esc(A.me.name)+'</b><small>Google கணக்குடன் உள்நுழைந்துள்ளீர்கள்</small></span><i>வெளியேறு</i></button>';
    var o=$('mout');$('who').onclick=function(e){e.preventDefault();o.click()};   // on this page the photo in the header does the same
    o.onclick=function(){if(!confirm('வெளியேறவா?'))return;o.disabled=true;
      subNow().then(function(s){return s&&A.api('/push/unsub',{method:'POST',body:{endpoint:s.endpoint}}).then(function(){return s.unsubscribe()}).then(function(){set('sc-push',{})})}).catch(function(){})
        .then(function(){return A.api('/logout',{method:'POST',body:{}})}).catch(function(){}).then(function(){A.out();location.reload()})}}
  else if(A.loginBtn)A.loginBtn(ac,'<b>போன் மாறினாலும் படித்த இடத்திலிருந்தே தொடர</b> உள்நுழையுங்கள்.');else ac.hidden=true;

  // dark colours for the whole site, reading pages too
  var th=$('theme');function dk(){return document.documentElement.classList.contains('dark')}
  function paintT(){th.setAttribute('aria-checked',dk())}paintT();
  th.addEventListener('click',function(){var m=get('sc-mode','paper');if(dk())set('sc-mode','night');else if(m==='night')set('sc-mode','paper');changed();paintT();segs();sample()});

  // reading settings and language
  var DEF={'sc-lang':'ta','sc-mode':'paper','sc-ff':'serif','sc-lh':'1.75','sc-flow':'page'},fs=get('sc-fs',innerWidth<640?16:18),S=$('msample');
  function segs(){document.querySelectorAll('.seg[data-k]').forEach(function(g){var v=get(g.dataset.k,DEF[g.dataset.k]);g.querySelectorAll('button').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.v==v)})});$('mfs').textContent=fs}
  function sample(){var c={paper:['#fff','#111'],sepia:['#f4ecd8','#3b2f1e'],night:['#0f0f0f','#e6e6e6']}[get('sc-mode','paper')]||['#fff','#111'];
    S.style.cssText='background:'+c[0]+';color:'+c[1]+';font-size:'+fs+'px;line-height:'+get('sc-lh','1.75')+';font-family:'+(get('sc-ff','serif')==='sans'?"'Noto Sans Tamil',sans-serif":"'Noto Serif Tamil',serif")}
  document.querySelector('.me').addEventListener('click',function(e){var b=e.target.closest('.seg button');if(!b)return;var g=b.parentNode,k=g.dataset.k;
    if(b.dataset.z){fs=Math.min(30,Math.max(14,fs+(+b.dataset.z)));set('sc-fs',fs);changed()}
    else if(k==='sc-lang'){if(get(k,'ta')!==b.dataset.v){set(k,b.dataset.v);location.reload()}return}
    else{set(k,b.dataset.v);changed()}
    segs();sample()});
  segs();sample();

  // notifications
  var nb=$('nbooks'),nr=$('nreplies'),nn=$('nnote'),can='serviceWorker' in navigator&&'PushManager' in window&&'Notification' in window;
  function say(t){nn.textContent=t;nn.hidden=!t}
  function paintN(){var p=get('sc-push',{}),ok=can&&Notification.permission==='granted';nb.setAttribute('aria-checked',!!(ok&&p.books));nr.setAttribute('aria-checked',!!(ok&&p.replies))}
  function subNow(){return can?navigator.serviceWorker.getRegistration(B+'/').then(function(r){return r?r.pushManager.getSubscription():null}):Promise.resolve(null)}
  function key(s){s=s.replace(/-/g,'+').replace(/_/g,'/');return Uint8Array.from(atob(s+'==='.slice((s.length+3)%4)),function(c){return c.charCodeAt(0)})}
  function flip(k){if(!A.api)return;if(!can){say(/iPhone|iPad/.test(navigator.userAgent)?'iPhone-ல் முதலில் தளத்தை முகப்புத் திரையில் சேர்த்து, அங்கிருந்து திறந்து இயக்குங்கள்.':'இந்த உலாவியில் அறிவிப்பு வசதி இல்லை. Chrome-ல் திறந்து பாருங்கள்.');return}
    var p=get('sc-push',{});if(Notification.permission!=='granted')p={};var on=!p[k];
    if(on&&k==='replies'&&!A.token){say('இதற்கு முதலில் உள்நுழையுங்கள்.');return}
    var q={books:!!p.books,replies:!!p.replies};q[k]=on;nb.disabled=nr.disabled=true;say('');
    (q.books||q.replies?Notification.requestPermission().then(function(r){if(r!=='granted')throw {error:'அறிவிப்புக்கு அனுமதி இல்லை. உலாவியின் தள அமைப்புகளில் Notifications-ஐ அனுமதியுங்கள்.'};
        return navigator.serviceWorker.register(B+'/sw.js')}).then(function(){return navigator.serviceWorker.ready}).then(function(r){return r.pushManager.getSubscription().then(function(s){return s||A.api('/config').then(function(c){if(!c.pushKey)throw {};return r.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key(c.pushKey)})})})})
        .then(function(s){return A.api('/push/sub',{method:'POST',body:{sub:s.toJSON(),books:q.books,replies:q.replies}})})
      :subNow().then(function(s){return s&&A.api('/push/unsub',{method:'POST',body:{endpoint:s.endpoint}}).then(function(){return s.unsubscribe()})}))
      .then(function(){set('sc-push',q);say(on?'இயக்கப்பட்டது ✓':'')}).catch(function(e){say(e&&e.error&&/[\u0b80-\u0bff]/.test(e.error)?e.error:'இயக்க முடியவில்லை. மீண்டும் முயலுங்கள்.')}).then(function(){nb.disabled=nr.disabled=false;paintN()})}
  nb.onclick=function(){flip('books')};nr.onclick=function(){flip('replies')};paintN();

  // install, downloads, history
  var inst=$('minst'),ev=null;addEventListener('beforeinstallprompt',function(e){e.preventDefault();ev=e});addEventListener('appinstalled',function(){inst.hidden=true});
  if(matchMedia('(display-mode: standalone),(display-mode: fullscreen)').matches||navigator.standalone)inst.hidden=true;
  inst.onclick=function(){if(ev){ev.prompt();ev=null}else alert(/iPhone|iPad/.test(navigator.userAgent)?'Safari-ல் கீழே உள்ள பகிர் பொத்தானைத் தொட்டு “Add to Home Screen” என்பதைத் தேர்ந்தெடுங்கள்.':'உலாவியின் ⋮ மெனுவைத் தொட்டு “Add to Home screen” அல்லது “Install app” என்பதைத் தேர்ந்தெடுங்கள்.')};
  var off=$('moff');if('caches' in window)caches.open('sc-books').then(function(c){return c.keys()}).then(function(l){var s={};l.forEach(function(r){var m=r.url.match(/\/books\/([^/]+)\//);if(m)s[m[1]]=1});var n=Object.keys(s).length;
    if(n){off.hidden=false;off.querySelector('small').textContent=n+' நூல்கள்'}}).catch(function(){});
  off.onclick=function(){if(!confirm('பதிவிறக்கிய நூல்களை இந்தப் போனிலிருந்து நீக்கவா?'))return;caches.delete('sc-books').then(function(){Object.keys(localStorage).forEach(function(k){if(k.indexOf('sc-off-')===0)localStorage.removeItem(k)});off.hidden=true})};
  $('mhist').onclick=function(){if(!confirm('படித்த வரலாறு முழுவதையும் அழிக்கவா? இதைத் திரும்பப் பெற முடியாது.'))return;
    (A.token?A.api('/progress',{method:'DELETE'}):Promise.resolve()).then(function(){['sc-progress','sc-last'].forEach(function(k){localStorage.removeItem(k)});location.reload()}).catch(function(){alert('அழிக்க முடியவில்லை. இணைப்பைப் பார்த்து மீண்டும் முயலுங்கள்.')})};

  // only for the site's owner: tell readers about new books
  if(A.token)A.api('/me').then(function(r){if(!r.user.admin)return;var m=$('madm');m.hidden=false;
    m.innerHTML='<h2>நிர்வாகி: புதிய நூல் அறிவிப்பு</h2><p class="mnote"></p><form><input required maxlength="80" placeholder="தலைப்பு (எ.கா. 20 புதிய நூல்கள்!)" aria-label="தலைப்பு"><textarea rows="2" maxlength="200" placeholder="செய்தி" aria-label="செய்தி"></textarea><input placeholder="இணைப்பு (விருப்பம்): /tamil/ அல்லது /books/dracula/" aria-label="இணைப்பு"><button class="btn">எல்லோருக்கும் அனுப்பு</button></form>';
    var n=m.querySelector('.mnote'),f=m.querySelector('form'),i=f.querySelectorAll('input'),b=f.querySelector('button');
    A.api('/push/count').then(function(c){n.textContent='அறிவிப்பை இயக்கியவர்கள்: '+c.n}).catch(function(){n.hidden=true});
    f.onsubmit=function(e){e.preventDefault();var u=i[1].value.trim().replace(/^https?:\/\/[^/]+/,'');if(!confirm('இந்த அறிவிப்பை எல்லோருக்கும் அனுப்பவா?'))return;b.disabled=true;var tot=0;
      (function go(after){return A.api('/push/send',{method:'POST',body:{title:i[0].value,body:f.querySelector('textarea').value,url:u||'/',after:after}}).then(function(r){tot+=r.sent;n.hidden=false;n.textContent='அனுப்பியது: '+tot;if(r.next)return go(r.next)})})(0)
        .then(function(){f.reset()}).catch(function(x){alert(x&&x.error||'அனுப்ப முடியவில்லை.')}).then(function(){b.disabled=false})}}).catch(function(){});
});
