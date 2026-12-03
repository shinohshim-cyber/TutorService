"""Private deterministic streaming Ollama fixture; excluded from runtime images."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time

DIGEST='b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2'
entered, release=threading.Event(), threading.Event()
active, maximum=0, 0
guard=threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,status,data):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path=='/api/tags':
            self.reply(200,{'models':[{'name':'gemma4:e2b','digest':DIGEST}]})
        elif self.path=='/control/status':
            self.reply(200,{'entered':entered.is_set(),'active':active,'maximum':maximum})
        elif self.path=='/control/reset':
            entered.clear();release.clear()
            self.reply(200,{'ok':True})
        elif self.path=='/control/release':
            release.set();self.reply(200,{'ok':True})
        else:
            self.reply(404,{})

    def do_POST(self):
        global active, maximum
        data=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
        if self.path=='/api/generate' and data.get('keep_alive')==0:
            self.reply(200,{'done':True,'done_reason':'unload'});return
        if self.path=='/api/embed' and data.get('input')==[] and data.get('keep_alive')==0:
            self.reply(200,{'embeddings':[]});return
        if self.path=='/api/show':
            self.reply(200,{'model_info':{'gemma.context_length':131072}});return
        messages=data.get('messages',[])
        question=messages[-1].get('content','')
        if self.path!='/api/chat' or data.get('options',{}).get('num_ctx')!=4096 or data.get('think') is not False or data.get('truncate') is not False or data.get('shift') is not False or any('general-chat-private-marker' in m.get('content','') for m in messages):
            self.reply(400,{'error':'Invalid context'});return
        if '[error]' in question:
            self.reply(500,{'error':'private-model-error'});return
        if '[timeout]' in question:
            time.sleep(12)
        with guard:
            active+=1;maximum=max(maximum,active)
        try:
            self.send_response(200);self.send_header('Content-Type','application/x-ndjson');self.end_headers()
            parts=['분모를 4로 맞추어 계산합니다. 1/2은 2/4이므로 같은 분모를 가진 분수를 더할 수 있습니다. ', '2/4 + 1/4 = 3/4입니다.']
            if '[empty]' in question:
                parts=[]
            for index,part in enumerate(parts):
                row={'model':'gemma4:e2b','created_at':'2026-12-02T00:00:00Z','message':{'role':'assistant','content':part},'done':False}
                self.wfile.write((json.dumps(row,ensure_ascii=False)+'\n').encode());self.wfile.flush()
                if index==0 and '[hold]' in question:
                    entered.set();release.wait(30)
            prompt_count=max(1,sum(len(m.get('content','').encode()) for m in messages)//3)
            if '[usage-overflow]' in question:prompt_count=9000
            self.wfile.write((json.dumps({'model':'gemma4:e2b','created_at':'2026-12-02T00:00:00Z','message':{'role':'assistant','content':''},'done':True,'done_reason':'stop','eval_count':40,'prompt_eval_count':prompt_count})+'\n').encode());self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError):
            pass
        finally:
            with guard:
                active-=1

ThreadingHTTPServer(('0.0.0.0',11435),Handler).serve_forever()
