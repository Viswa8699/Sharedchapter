// Runs first on every chapter page: dark mode, icons, fonts. Kept here so it is not stored in 17,000 pages.
(function(){var d=document,h=d.head,s=d.currentScript,B=(s&&s.getAttribute('src')||'').split('/assets/')[0];
try{if(JSON.parse(localStorage.getItem('sc-theme'))==='dark'){d.documentElement.classList.add('dark');var m=d.querySelector('meta[name=theme-color]');if(m)m.content='#0f0f0f'}}catch(e){}
try{if(JSON.parse(localStorage.getItem('sc-lang'))==='en')d.documentElement.classList.add('en')}catch(e){}
function l(rel,href,x){var k=d.createElement('link');k.rel=rel;if(x==='c')k.crossOrigin='';else if(x)k.type=x;k.href=href;h.appendChild(k)}
l('preconnect','https://fonts.gstatic.com','c');
l('stylesheet','https://fonts.googleapis.com/css2?family=Inter:wght@500;700;800&family=Noto+Sans+Tamil:wght@400;500;700;800&family=Noto+Serif+Tamil:wght@400;600;700&family=Playfair+Display:ital,wght@0,600;1,500&display=swap');
l('icon',B+'/assets/icon.svg','image/svg+xml');l('manifest',B+'/manifest.json');l('apple-touch-icon',B+'/assets/icon-192.png');
})();
