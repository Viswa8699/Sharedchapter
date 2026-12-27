// Shared Chapter in English: swaps the site's own words. The books, introductions and what readers wrote stay as they are.
(function(){var D=__DATA__,T=/[\u0b80-\u0bff]/,root=document.documentElement,
 SKIP='#text>p:not(.ch):not(.note),#text>h1,.cmt p,.cmt b,.po header b,.pb,blockquote,textarea,script,style,.about,.msample,.lang,.cv,.seg [data-v=ta]',
 R=D.r.map(function(x){return [new RegExp('^'+x[0]+'$'),x[1]]});
function one(s){if(Object.prototype.hasOwnProperty.call(D.s,s))return D.s[s];if(Object.prototype.hasOwnProperty.call(D.t,s))return D.t[s];
  for(var i=0;i<R.length;i++)if(R[i][0].test(s))return s.replace(R[i][0],function(){var a=arguments;return R[i][1].replace(/\$(\d)/g,function(_,n){var g=a[n]||'';return T.test(g)?one(g)||g:g})});return null}
function tr(s){if(!s||!T.test(s))return s;var m=s.match(/^(\s*)([\s\S]*?)(\s*)$/),x=m[2].replace(/\s+/g,' '),r=one(x);
  if(r===null&&x.indexOf('·')>=0)r=x.split('·').map(function(p){var q=p.trim(),o=one(q);return p.replace(q,function(){return o===null?q:o})}).join('·');
  return r===null?s:m[1]+r+m[3]}
function txt(n){var p=n.parentElement;if(!p||p.closest(SKIP))return;var v=tr(n.data);if(v!==n.data)n.data=v}
function att(el){['placeholder','aria-label','title'].forEach(function(a){var v=el.getAttribute(a);if(v&&T.test(v)){var w=tr(v);if(w!==v)el.setAttribute(a,w)}})}
function walk(n){if(n.nodeType===3)return txt(n);if(n.nodeType!==1)return;if(n.closest('svg'))return;if(!n.closest(SKIP)||n.tagName==='TEXTAREA')att(n);
  var w=document.createTreeWalker(n,5),c;while(c=w.nextNode())c.nodeType===3?txt(c):c.closest(SKIP)&&c.tagName!=='TEXTAREA'||att(c)}
walk(document.body);document.title=document.title.split(' – ').map(tr).join(' – ');root.classList.add('ok');
new MutationObserver(function(l){l.forEach(function(m){if(m.type==='characterData')txt(m.target);else m.addedNodes.forEach(walk)})}).observe(document.body,{childList:true,subtree:true,characterData:true});
['alert','confirm'].forEach(function(f){var o=window[f].bind(window);window[f]=function(s){return o(tr(String(s)))}});
})();
