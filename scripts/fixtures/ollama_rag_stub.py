"""Private controlled embed/chat protocol fixture; never in application images."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import hashlib,json,math,threading
GEN='b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2'
EMBED='7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab'
entered,release=threading.Event(),threading.Event();release.set()
mode='normal'
chat_entered,chat_preview,chat_release=threading.Event(),threading.Event(),threading.Event();chat_preview.set();chat_release.set()
chat_error=False
def vector(text):
    topics=('분수','방정식','확률','광합성','삼각형','영어','역사','소수')
    values=[0.001]*1024
    for i,topic in enumerate(topics):
        if topic in text:values[i]=1
    if max(values)<1:values[8]=1
    norm=math.sqrt(sum(v*v for v in values));return [v/norm for v in values]
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,code,data):
        raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        global mode,chat_error
        if self.path=='/api/tags':return self.reply(200,{'models':[{'name':'gemma4:e2b','digest':GEN},{'name':'bge-m3:latest','digest':EMBED if mode!='digest' else 'bad'}]})
        action=self.path.removeprefix('/control/')
        if action=='chat-hold':chat_entered.clear();chat_preview.clear();chat_release.clear();chat_error=False
        elif action=='chat-preview':chat_preview.set()
        elif action=='chat-error':chat_error=True
        elif action=='hold':entered.clear();release.clear();mode='normal'
        elif action=='release':release.set();mode='normal';chat_error=False;chat_preview.set();chat_release.set()
        elif action in ('dimension','digest','error'):mode=action
        elif action!='status':return self.reply(404,{})
        self.reply(200,{'entered':entered.is_set(),'mode':mode,'chatEntered':chat_entered.is_set()})
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
        if self.path=='/api/generate' and data.get('keep_alive')==0:return self.reply(200,{'done':True,'done_reason':'unload'})
        if self.path=='/api/embed' and data.get('input')==[] and data.get('keep_alive')==0:return self.reply(200,{'embeddings':[]})
        if self.path=='/api/show':return self.reply(200,{'model_info':{'fixture.context_length':131072}})
        if self.path=='/api/embed':
            if data.get('truncate') is not False or data.get('model')!='bge-m3:latest':return self.reply(400,{})
            entered.set();release.wait(35)
            if mode=='error':return self.reply(503,{})
            rows=[vector(t) for t in data['input']]
            if mode=='dimension':rows=[v[:3] for v in rows]
            return self.reply(200,{'embeddings':rows})
        if self.path!='/api/chat':return self.reply(404,{})
        if chat_error:return self.reply(503,{})
        chat_entered.set();chat_preview.wait(60)
        messages=data.get('messages',[]);question=messages[-1]['content']
        if data.get('truncate') is not False or data.get('shift') is not False:return self.reply(400,{})
        answer='분수 덧셈은 분모를 같게 만든 뒤 분자를 더합니다. 1/2 + 1/4 = 3/4입니다.'
        if any('[자료1]' in m.get('content','') for m in messages):answer+=' [자료1]'
        if '[forge]' in question:answer+=' [자료99]'
        self.send_response(200);self.send_header('Content-Type','application/x-ndjson');self.end_headers()
        rows=[{'message':{'role':'assistant','content':answer},'done':False},{'message':{'role':'assistant','content':''},'done':True,'prompt_eval_count':max(1,sum(len(m.get('content','').encode()) for m in messages)//3),'eval_count':70}]
        try:
            for i,row in enumerate(rows):
                if i:chat_release.wait(60)
                self.wfile.write((json.dumps({'model':'gemma4:e2b',**row},ensure_ascii=False)+'\n').encode());self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError):pass
ThreadingHTTPServer(('0.0.0.0',11436),Handler).serve_forever()
