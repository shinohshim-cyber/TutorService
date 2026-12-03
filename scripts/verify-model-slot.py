"""Verify one shared Linux model lock across the two containers, including process death."""
import importlib.util,time,uuid
from pathlib import Path
spec=importlib.util.spec_from_file_location('env',Path(__file__).with_name('verify-environment.py'));env=importlib.util.module_from_spec(spec);spec.loader.exec_module(env)
nonce='model_slot_'+uuid.uuid4().hex
marker='/tmp/'+nonce+'.pid'
holder="import fcntl,os,time; from pathlib import Path; task='"+nonce+"'; f=open(os.environ['OLLAMA_SERIAL_PATH'],'a+b'); fcntl.flock(f,fcntl.LOCK_EX); Path('"+marker+"').write_text(str(os.getpid())); time.sleep(60)"
probe="""import os,fcntl
f=open(os.environ['OLLAMA_SERIAL_PATH'],'a+b')
try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);print('ACQUIRED')
except BlockingIOError:print('BLOCKED')
finally:f.close()
"""
def stop():
    code="""import os,signal
from pathlib import Path
p=Path('MARKER')
if p.exists():
 pid=int(p.read_text());cmd=Path('/proc/'+str(pid)+'/cmdline')
 if cmd.exists() and b'NONCE' in cmd.read_bytes():os.kill(pid,signal.SIGKILL)
 p.unlink(missing_ok=True)
""".replace('MARKER',marker).replace('NONCE',nonce)
    env.command('exec','-T','ai-service','python','-c',code)
try:
    env.command('exec','-T','-d','ai-service','python','-c',holder)
    started=False
    for _ in range(40):
        if env.command('exec','-T','ai-service','python','-c',"from pathlib import Path; print(Path('"+marker+"').exists())")=='True':started=True;break
        time.sleep(.1)
    assert started,'Model lock holder did not start'
    assert env.command('exec','-T','ai-worker','python','-c',probe)=='BLOCKED'
    stop()
    assert env.command('exec','-T','ai-worker','python','-c',probe)=='ACQUIRED'
    print('PASS: shared model lock excludes concurrent containers and SIGKILL releases it without stale lease')
finally:stop()
