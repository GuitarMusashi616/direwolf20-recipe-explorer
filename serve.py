"""Host the Recipe Explorer for every device on your network / Wi-Fi.

Usage:  python serve.py [port]        (default port 8000)
Then open one of the printed http://<your-ip>:<port>/ addresses on any phone or PC on the same network.
Stop with Ctrl+C.
"""
import gzip, http.server, os, socket, sys, threading

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
COMPRESS = ('.html', '.js', '.css', '.json', '.md')
_gz_cache = {}            # path -> (mtime, gzipped bytes)
_gz_lock = threading.Lock()


def gzipped(path):
    """Gzip text files once (data.js shrinks ~12 MB -> ~2 MB), re-done only when the file changes."""
    mtime = os.path.getmtime(path)
    with _gz_lock:
        hit = _gz_cache.get(path)
        if hit and hit[0] == mtime:
            return hit[1]
        data = gzip.compress(open(path, 'rb').read(), 6)
        _gz_cache[path] = (mtime, data)
        return data


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def do_GET(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            path = os.path.join(path, 'index.html')
        # never serve the build tooling / caches
        rel = os.path.relpath(path, ROOT).replace('\\', '/')
        if rel.startswith(('tools/', 'build/')) or rel.endswith('.py'):
            self.send_error(404)
            return
        if (os.path.isfile(path) and path.endswith(COMPRESS)
                and 'gzip' in self.headers.get('Accept-Encoding', '')):
            data = gzipped(path)
            self.send_response(200)
            self.send_header('Content-Type', self.guess_type(path))
            self.send_header('Content-Encoding', 'gzip')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(data)
            return
        super().do_GET()

    def end_headers(self):
        if self.path.startswith('/icons/'):
            self.send_header('Cache-Control', 'max-age=3600')
        super().end_headers()

    def log_message(self, fmt, *args):
        pass  # keep the console quiet


def lan_ips():
    ips = set()
    try:  # the address used for the default route (the real Wi-Fi/Ethernet one)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith('127.'))


if __name__ == '__main__':
    server = http.server.ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    print('Recipe Explorer is being served from', ROOT)
    print(f'  this PC:          http://localhost:{PORT}/')
    for ip in lan_ips():
        print(f'  other devices:    http://{ip}:{PORT}/')
    print('If other devices cannot connect, allow Python through Windows Firewall (Private networks).')
    print('Press Ctrl+C to stop.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nstopped')
