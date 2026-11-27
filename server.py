"""平头哥本机启动服务：仅监听当前电脑，不对局域网开放。"""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import argparse, json, urllib.request, webbrowser

ROOT=Path(__file__).resolve().parent
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT/'www'),**kwargs)
    def do_GET(self):
        if self.path=='/ptg-health':
            body=json.dumps({'app':'pingtouge-stock','version':'1.2.0'}).encode()
            self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        else:super().do_GET()
    def list_directory(self,path):self.send_error(403,'Directory listing disabled')
    def log_message(self,*args):pass

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8787);parser.add_argument('--no-browser',action='store_true');args=parser.parse_args()
    url=f'http://127.0.0.1:{args.port}'
    try:server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError:
        try:
            with urllib.request.urlopen(url+'/ptg-health',timeout=2) as r:identity=json.load(r)
            if identity.get('app')!='pingtouge-stock':raise ValueError('Port occupied')
        except Exception:raise SystemExit('端口被其他程序占用，请先关闭占用程序后重试。')
        if not args.no_browser:webbrowser.open(url+'/web.html')
    else:
        if not args.no_browser:webbrowser.open(url+'/web.html')
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:server.server_close()
