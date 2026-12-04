"""Servidor HTTP da demonstração, sem dependências de framework."""
import json
import logging
import os
from pathlib import Path
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from api import service
from common.store import Store

ROOT = Path(__file__).parent
LOG = logging.getLogger('api')

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup(); self.connection.settimeout(30)

    def send_data(self, status, data, content_type='application/json; charset=utf-8'):
        if not isinstance(data,bytes): data = json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff'); self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError): pass

    def do_GET(self): self.dispatch('GET')
    def do_POST(self): self.dispatch('POST')

    def dispatch(self, method):
        path=urlsplit(self.path).path
        try:
            if method=='GET' and path=='/saude': return self.send_data(200,{'status':'ok','host':os.uname().nodename if hasattr(os,'uname') else os.environ.get('COMPUTERNAME','local')})
            if method=='GET' and path=='/api/info':
                return self.send_data(200,{'environment':'local' if os.getenv('PC_ENDPOINT') else 'aws'})
            static={'/':('templates/index.html','text/html; charset=utf-8'),'/static/app.js':('static/app.js','application/javascript; charset=utf-8'),'/static/style.css':('static/style.css','text/css; charset=utf-8')}
            if method=='GET' and path in static:
                file,typ=static[path]; return self.send_data(200,(ROOT/file).read_bytes(),typ)
            if method=='POST' and path=='/api/jobs':
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=20*1024*1024: return self.send_data(413,{'error':'Corpo ausente ou muito grande.'})
                payload=json.loads(self.rfile.read(length))
                return self.send_data(202,service.submit(Store(),self.headers.get('Idempotency-Key'),payload))
            if method=='GET' and path=='/api/jobs':
                return self.send_data(200,[{'job_id':x['job_id'],'created':x['created'],'documents':int(x['count'])} for x in Store().history()])
            m=re.fullmatch(r'/api/jobs/([0-9a-f]{32})(/results)?',path)
            if method=='GET' and m:
                data=(service.results if m[2] else service.status)(Store(),m[1])
                return self.send_data(200 if data is not None else 404,data if data is not None else {'error':'Verificação inexistente.'})
            return self.send_data(404,{'error':'Rota inexistente.'})
        except service.Conflict as e: self.send_data(409,{'error':str(e)})
        except (ValueError,UnicodeError) as e: self.send_data(400,{'error':str(e)})
        except Exception:
            LOG.exception('Falha na requisição'); self.send_data(503,{'error':'Serviço temporariamente indisponível. Repita com a mesma chave.'})

if __name__=='__main__':
    logging.basicConfig(level=logging.INFO)
    server=ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Handler)
    print('API na porta',server.server_port,flush=True); server.serve_forever()
