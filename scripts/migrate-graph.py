"""Explicit versioned Neo4j schema operation; run from repository root."""
import importlib.util,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('environment',ROOT/'scripts/verify-environment.py')
env=importlib.util.module_from_spec(spec);spec.loader.exec_module(env)


def rpc(operation,payload,expected=200):
    code='''import hashlib,json,os,time,uuid,urllib.request,urllib.error,jwt
raw=PAYLOAD.encode();now=int(time.time())
claims={'iss':'tutor-spring','aud':'tutor-ai','sub':'tutor-backend','scope':'tutor:graph','jti':str(uuid.uuid4()),'iat':now,'nbf':now,'exp':now+30,'bodyHash':hashlib.sha256(raw).hexdigest()}
token=jwt.encode(claims,bytes.fromhex(os.environ['AI_SERVICE_JWT_KEY']),algorithm='HS256')
request=urllib.request.Request('http://127.0.0.1:8000/internal/v1/ai/graph/OPERATION',data=raw,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
try:
 response=urllib.request.urlopen(request,timeout=55);print(json.dumps({'status':response.status,'data':json.load(response)}))
except urllib.error.HTTPError as e:print(json.dumps({'status':e.code,'data':json.load(e)}))
'''.replace('PAYLOAD',repr(json.dumps(payload,separators=(',',':')))).replace('OPERATION',operation)
    result=json.loads(env.command('exec','-T','ai-service','python','-c',code))
    assert result['status']==expected,(operation,result['status'])
    return result['data']


if __name__=='__main__':
    result=rpc('schema',{'version':1});assert result['ready'];print(json.dumps(result))
