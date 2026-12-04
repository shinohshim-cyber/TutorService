"""Check tracked/untracked source and reachable Git history without printing secrets."""
import re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)


def main():
    names=git('ls-files','--cached','--others','--exclude-standard','-z').decode('utf-8').split('\0');names=sorted(set(n for n in names if n))
    local=[]
    for line in (ROOT/'.env').read_text('utf-8-sig').splitlines():
        if line.startswith('#') or '=' not in line:continue
        value=line.split('=',1)[1].strip()
        if len(value)>=32:local.append(value.encode())
    patterns=[re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),re.compile(rb'\bgh[pousr]_[A-Za-z0-9]{36,}\b'),re.compile(rb'\bgithub_pat_[A-Za-z0-9_]{60,}\b')]
    def secret(data):return any(v in data for v in local) or any(p.search(data) for p in patterns)
    docs=0
    for name in names:
        path=ROOT/name
        if not path.is_file():continue
        data=path.read_bytes()
        if secret(data):raise AssertionError('Secret pattern or local value in source: '+name)
        if path.suffix=='.md':
            text=data.decode('utf-8-sig');assert text.strip(),name;assert len(re.findall(r'^```',text,re.M))%2==0,name
            for target in re.findall(r'\]\(([^)]+)\)',text):
                if ':' in target or target.startswith('#'):continue
                assert (path.parent/target.split('#')[0].replace('%20',' ')).exists(),name
            docs+=1
    objects=[line.split()[0] for line in git('rev-list','--objects','--all').decode().splitlines()]
    # cat-file output stays in memory; never echo old source or credential candidates.
    proc=subprocess.Popen(['git','cat-file','--batch'],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    count=0
    try:
        for oid in objects:
            proc.stdin.write((oid+'\n').encode());proc.stdin.flush();header=proc.stdout.readline().split()
            assert len(header)==3,'Unreadable Git object';size=int(header[2]);body=proc.stdout.read(size);assert proc.stdout.read(1)==b'\n'
            if header[1]==b'blob':
                count+=1
                if secret(body):raise AssertionError('Secret pattern or local value in reachable Git blob: '+oid)
    finally:
        proc.stdin.close();proc.stdout.close();proc.wait(timeout=10)
    assert proc.returncode==0,'Git history inspection failed'
    print(f'PASS source/history: {len(names)} files, {count} reachable blobs, {docs} Markdown files; {len(local)} local secret values and private-key/GitHub-token patterns absent')


if __name__=='__main__':main()
