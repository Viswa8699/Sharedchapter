// Books of the second shelf are static files of this Worker (see site/shelf.py) and are served before this code runs.
// Anything else under /books/ belongs to GitHub Pages: pass it on unchanged.
export default { fetch: request => fetch(request) };
