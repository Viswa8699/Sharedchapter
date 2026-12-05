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
