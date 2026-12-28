"""Extra outputs for the site: the offline service worker and an EPUB of each book."""
import datetime, html, os, uuid, zipfile

SW = r"""// Shared Chapter: keep pages the reader opened (or saved for offline) so they open without internet.
const C = 'sc-__V__';
self.addEventListener('install', e => { self.skipWaiting(); });
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(
  ks.filter(k => k.startsWith('sc-') && k !== C && k !== 'sc-books').map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const r = e.request; if (r.method !== 'GET') return;
  const u = new URL(r.url);
  if (u.origin !== location.origin && !/fonts\.(googleapis|gstatic)\.com$/.test(u.host)) return;
  e.respondWith(fetch(r).then(res => {
      if (res.ok) { const cp = res.clone(); caches.open(C).then(c => c.put(r, cp)); }
      return res;
    }).catch(() => caches.match(r, { ignoreSearch: true }).then(m => m || caches.open('sc-books').then(c => c.match(r, { ignoreSearch: true })))));
});
// notifications (only for readers who turned them on in the settings)
self.addEventListener('push', e => {
  let d = {}; try { d = e.data.json(); } catch (x) {}
  e.waitUntil(self.registration.showNotification(d.title || 'Shared Chapter', { body: d.body || '', icon: 'assets/icon-192.png', tag: d.tag || 'sc', data: d.url || '/' }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const to = new URL(e.notification.data || '/', self.registration.scope).href;
  if (!to.startsWith(self.registration.scope)) return;
  e.waitUntil(self.clients.matchAll({ type: 'window' }).then(l => l.length && l[0].navigate ? l[0].focus().then(w => w.navigate(to)).catch(() => self.clients.openWindow(to)) : self.clients.openWindow(to)));
});
"""


def make_epub(b, out, root, site_url):
    """A simple EPUB 3 of the whole book, for Kindle (Send to Kindle), Google Play Books and Apple Books."""
    x = lambda t: html.escape(t or "", quote=True)
    uid = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, site_url + "/books/" + b["slug"]))
    cover = os.path.join(root, "books", b["slug"], "cover.jpg")
    chs = b["chapters"]

    def head(t):
        return ('<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" '
                'xmlns:epub="http://www.idpf.org/2007/ops" lang="ta" xml:lang="ta"><head><meta charset="utf-8"/>'
                f'<title>{x(t)}</title><style>body{{line-height:1.8}} h1{{font-size:1.5em;margin:1em 0}} p{{margin:0 0 .9em}}</style></head><body>')

    z = zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED)
    z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
    z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
               '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
    items, spine = [], []
    for c in chs:
        fn = f"ch{c['n']}.xhtml"
        z.writestr("OEBPS/" + fn, head(c["title"]) + f"<h1>{x(c['title'])}</h1>" + "".join(("<p><b>" + x(p[2:]) + "</b></p>") if p.startswith("§§") else "<p>" + x(p).replace("\n", "<br/>") + "</p>" for p in c["paras"]) + "</body></html>")
        items.append(f'<item id="c{c["n"]}" href="{fn}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="c{c["n"]}"/>')
    note = (f"மின்னூல்: Shared Chapter – {site_url}. மூலம்: {x(b.get('source_name', ''))}." if b.get("original_ta") else
            f"தமிழாக்கம்: Shared Chapter – {site_url}. மூல நூல் பொது உரிமை (Public Domain). AI உதவியுடன் மொழிபெயர்க்கப்பட்டது.")
    z.writestr("OEBPS/title.xhtml", head(b["title_ta"]) + f'<h1>{x(b["title_ta"])}</h1><p>{x(b["author_ta"])}' + (f' ({x(b["author_en"])}, <i>{x(b["title_en"])}</i>)' if b["title_en"] else "") + '</p>'
               f'<p>{x(b.get("about", ""))}</p><p>{note}</p></body></html>')
    z.writestr("OEBPS/nav.xhtml", head("பொருளடக்கம்") + '<nav epub:type="toc"><h1>பொருளடக்கம்</h1><ol>'
               + "".join(f'<li><a href="ch{c["n"]}.xhtml">{x(c["title"])}</a></li>' for c in chs) + "</ol></nav></body></html>")
    cv = ""
    if os.path.exists(cover):
        z.write(cover, "OEBPS/cover.jpg")
        cv = '<item id="cover" href="cover.jpg" media-type="image/jpeg" properties="cover-image"/>'
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    opf = ('<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id" xml:lang="ta">'
           '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           f'<dc:identifier id="id">{uid}</dc:identifier><dc:title>{x(b["title_ta"])}</dc:title><dc:creator>{x(b["author_ta"])}</dc:creator>'
           '<dc:language>ta</dc:language><dc:publisher>Shared Chapter</dc:publisher>'
           f'<meta property="dcterms:modified">{now}</meta>' + ('<meta name="cover" content="cover"/>' if cv else '') + '</metadata>'
           '<manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
           '<item id="title" href="title.xhtml" media-type="application/xhtml+xml"/>' + cv + "".join(items) + '</manifest>'
           '<spine><itemref idref="title"/><itemref idref="nav"/>' + "".join(spine) + '</spine></package>')
    z.writestr("OEBPS/content.opf", opf)
    z.close()
