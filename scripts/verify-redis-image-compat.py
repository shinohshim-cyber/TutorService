"""Round-trip synthetic AOF/RDB/JSON/Search/Streams across the two Redis8.12 images.

Only a nonce-labelled disposable volume/containers are touched. No project volumes,
credentials, host ports or external networks are used.
"""
import importlib.util,json,re,subprocess,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('env',ROOT/'scripts/verify-environment.py');env=importlib.util.module_from_spec(s);s.loader.exec_module(env)
OLD='redis:8@sha256:56a1737794e36c3ebe8a4544a8ab421af3ab1a6488fb2238aec228c404933fed'
NEW='tutorservice-redis:8.12.0-security'


def docker(*args):
    r=subprocess.run([env.DOCKER,*args],capture_output=True,text=True,encoding='utf-8',timeout=90)
    if r.returncode:raise RuntimeError('Isolated Redis compatibility command failed: '+args[0])
    return r.stdout.strip()


def wait(work):
    until=time.monotonic()+30
    while time.monotonic()<until:
        try:
            if work():return
        except RuntimeError:pass
        time.sleep(.2)
    raise AssertionError('Isolated Redis was not ready')


def main():
    candidate=docker('image','inspect','--format','{{.Id}}',NEW)
    if not re.fullmatch('sha256:[0-9a-f]{64}',candidate):raise RuntimeError('Invalid Redis candidate image')
    nonce=uuid.uuid4().hex;volume='ts-security-redis-'+nonce;names=[];created=False
    assert re.fullmatch('ts-security-redis-[0-9a-f]{32}',volume)
    def cli(name,*args):return docker('exec',name,'redis-cli','-s','/tmp/tutor-probe.sock','--json',*args)
    def search_count(name):
        result=json.loads(cli(name,'FT.SEARCH','tutor-probe','@topic:{fraction}'))
        return result.get('total_results') if isinstance(result,dict) else result[0]
    def launch(image,step,appendonly=True):
        name=volume+'-'+step;names.append(name)
        docker('run','-d','--name',name,'--network','none','--cap-drop','ALL','--user','redis','--mount','type=volume,source='+volume+',target=/data','--entrypoint','redis-server',image,'--port','0','--unixsocket','/tmp/tutor-probe.sock','--dir','/data','--appendonly','yes' if appendonly else 'no','--appendfsync','always','--loadmodule','/usr/local/lib/redis/modules/rejson.so','--loadmodule','/usr/local/lib/redis/modules/redisearch.so')
        wait(lambda:json.loads(cli(name,'PING'))=='PONG');return name
    try:
        docker('volume','create','--label','com.tutorservice.verification=redis-compat','--label','com.tutorservice.nonce='+nonce,volume);created=True
        # This fresh test-only volume needs ownership once; the production volumes are never mounted.
        docker('run','--rm','--network','none','--cap-drop','ALL','--cap-add','CHOWN','--mount','type=volume,source='+volume+',target=/data','--entrypoint','sh',OLD,'-c','chown 999:999 /data')
        old=launch(OLD,'old')
        modules=json.loads(cli(old,'MODULE','LIST'));old_modules={x['name']:x['ver'] for x in modules}
        cli(old,'SET','synthetic-key','fixture');cli(old,'JSON.SET','subject:1','$','{"topic":"fraction"}')
        cli(old,'FT.CREATE','tutor-probe','ON','JSON','PREFIX','1','subject:','SCHEMA','$.topic','AS','topic','TAG')
        entry=json.loads(cli(old,'XADD','synthetic-queue','*','jobId','fixture'))
        cli(old,'XGROUP','CREATE','synthetic-queue','tutor','0');cli(old,'XREADGROUP','GROUP','tutor','old','COUNT','1','STREAMS','synthetic-queue','>')
        cli(old,'BGREWRITEAOF');wait(lambda:'aof_rewrite_in_progress:0' in cli(old,'INFO','persistence'))
        docker('stop',old)
        new=launch(candidate,'new');assert {x['name']:x['ver'] for x in json.loads(cli(new,'MODULE','LIST'))}==old_modules
        assert json.loads(cli(new,'GET','synthetic-key'))=='fixture'
        assert json.loads(json.loads(cli(new,'JSON.GET','subject:1')))['topic']=='fraction'
        wait(lambda:search_count(new)==1)
        assert json.loads(cli(new,'XPENDING','synthetic-queue','tutor'))[0]==1
        claimed=json.loads(cli(new,'XAUTOCLAIM','synthetic-queue','tutor','new','0','0-0','COUNT','1'));assert claimed[1][0][0]==entry
        cli(new,'XACK','synthetic-queue','tutor',entry);assert json.loads(cli(new,'XPENDING','synthetic-queue','tutor'))[0]==0
        cli(new,'SET','roundtrip-key','verified');cli(new,'BGREWRITEAOF');wait(lambda:'aof_rewrite_in_progress:0' in cli(new,'INFO','persistence'));docker('stop',new)
        back=launch(OLD,'back');assert json.loads(cli(back,'GET','roundtrip-key'))=='verified';assert json.loads(cli(back,'XPENDING','synthetic-queue','tutor'))[0]==0
        wait(lambda:search_count(back)==1)
        # Exercise standalone RDB loading too; AOF replay alone does not prove this path.
        assert json.loads(cli(back,'SAVE'))=='OK';docker('stop',back)
        rdb=launch(candidate,'rdb',appendonly=False)
        assert json.loads(cli(rdb,'GET','roundtrip-key'))=='verified'
        assert json.loads(json.loads(cli(rdb,'JSON.GET','subject:1')))['topic']=='fraction'
        assert json.loads(cli(rdb,'XPENDING','synthetic-queue','tutor'))[0]==0
        wait(lambda:search_count(rdb)==1)
        cli(rdb,'SET','rdb-key','verified');assert json.loads(cli(rdb,'SAVE'))=='OK';docker('stop',rdb)
        rdb_back=launch(OLD,'rdb-back',appendonly=False)
        assert json.loads(cli(rdb_back,'GET','rdb-key'))=='verified'
        assert json.loads(json.loads(cli(rdb_back,'JSON.GET','subject:1')))['topic']=='fraction'
        assert json.loads(cli(rdb_back,'XPENDING','synthetic-queue','tutor'))[0]==0
        wait(lambda:search_count(rdb_back)==1)
        print('PASS Redis8.12 image round-trip: AOF/RDB, JSON/Search, group pending reclaim/ACK and writes; module versions unchanged',flush=True)
    finally:
        for name in names:
            assert name.startswith(volume+'-');subprocess.run([env.DOCKER,'rm','-f',name],capture_output=True,timeout=30)
        if created:
            metadata=json.loads(docker('volume','inspect',volume))[0]
            assert metadata['Labels'].get('com.tutorservice.nonce')==nonce and metadata['Labels'].get('com.tutorservice.verification')=='redis-compat'
            docker('volume','rm',volume)
        print('PASS Redis compatibility cleanup: only nonce-labelled scratch resources removed',flush=True)


if __name__=='__main__':main()
