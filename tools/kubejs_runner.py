"""Runs the pack's KubeJS server/startup scripts in a browser against a mock API.

Usage: python kubejs_runner.py <instance_dir> [port]
Then open http://localhost:<port>/ in a browser; the page evaluates the scripts and
POSTs the recorded recipe changes back, which are saved to build/kubejs_out.json.
"""
import json, os, re, sys, glob, zipfile, http.server

INST = os.path.abspath(sys.argv[1])
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'build', 'kubejs_out.json')
os.makedirs(os.path.dirname(OUT), exist_ok=True)


def mod_ids():
    ids = {'minecraft', 'neoforge', 'kubejs'}
    for j in glob.glob(os.path.join(INST, 'mods', '*.jar')):
        try:
            z = zipfile.ZipFile(j)
            t = z.read('META-INF/neoforge.mods.toml').decode('utf8', 'replace')
            ids.update(re.findall(r'modId\s*=\s*"([^"]+)"', t))
        except Exception:
            pass
    return sorted(ids)


def scripts(folder):
    out = []
    for p in glob.glob(os.path.join(INST, 'kubejs', folder, '**', '*.js'), recursive=True):
        src = open(p, encoding='utf8').read()
        m = re.search(r'priority\s*:\s*(-?\d+)', src[:300])
        out.append((-(int(m.group(1)) if m else 0), os.path.relpath(p, INST), src))
    out.sort()
    return [(n, s) for _, n, s in out]


PAGE = """<!doctype html><meta charset=utf-8><title>kjs</title>
<script>window.__LOADED_MODS = %s;</script>
<script>%s</script>
<script>
const FILES = %s;
const log = [];
for (const [name, src] of FILES) {
  try { new Function(src)(); log.push('ok ' + name); } catch (e) { log.push('ERR ' + name + ': ' + e); }
}
const out = window.__runKJS();
out.log = log;
fetch('/save', {method: 'POST', body: JSON.stringify(out)}).then(r => r.text()).then(t => document.body.textContent = 'saved: ' + t + ' | recipes ' + out.recipes.length + ' removes ' + out.removes.length + ' errors ' + out.errors.length + ' | ' + log.join(' ; '));
</script><body>running…</body>"""


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        mock = open(os.path.join(HERE, 'kubejs_mock.js'), encoding='utf8').read()
        files = scripts('startup_scripts') + scripts('server_scripts')
        body = (PAGE % (json.dumps(mod_ids()), mock, json.dumps(files).replace('</', '<\\/'))).encode('utf8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers['Content-Length'])
        data = self.rfile.read(n)
        open(OUT, 'wb').write(data)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'ok')


http.server.HTTPServer(('127.0.0.1', PORT), H).serve_forever()
