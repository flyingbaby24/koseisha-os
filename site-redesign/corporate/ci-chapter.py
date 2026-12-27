"""Load the real dynamically mounted fragment on both localized guide pages."""
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from functools import partial
from threading import Thread
from tempfile import TemporaryDirectory
from subprocess import run,PIPE
import os,shutil,re
browser=os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
assert browser
class Local(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Content-Security-Policy',"connect-src 'self'; default-src 'self' data: blob: 'unsafe-inline'")
        super().end_headers()
    def log_message(self,*a):pass
with ThreadingHTTPServer(('127.0.0.1',0),partial(Local,directory='docs')) as server:
    worker=Thread(target=server.serve_forever,daemon=True)
    worker.start()
    try:
        for lang,file in [('ja','index-ja.html'),('en','index.html')]:
            with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                u=f'http://127.0.0.1:{server.server_port}/research/embedding/{file}#ch5'
                html=run([browser,'--headless','--disable-background-networking','--disable-gpu','--no-first-run',
                    '--user-data-dir='+str(Path(tmp).resolve()),'--virtual-time-budget=4000','--dump-dom',u],
                    stdout=PIPE,stderr=PIPE,timeout=45,check=True).stdout.decode('utf8')
                assert re.search(r'<section id="ch5"(?: [^>]*)?>.*?<div id="library"[^>]*><div class="panel">',html,re.S),lang
                print(lang,'#ch5 mounted')
    finally:
        server.shutdown()
        worker.join()
