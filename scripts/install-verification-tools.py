"""Install checksum-pinned official SBOM/scanner binaries inside this workspace."""
import hashlib,io,json,os,platform,subprocess,sys,tarfile,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'.tools/security'


def main():
    system='windows' if sys.platform=='win32' else 'linux' if sys.platform.startswith('linux') else None
    if not system or platform.machine().lower() not in ('amd64','x86_64'):raise SystemExit('Unsupported verification platform')
    TARGET.mkdir(parents=True,exist_ok=True)
    for name,settings in json.loads((ROOT/'verification/tools.lock.json').read_text('utf-8')).items():
        item=settings[system];filename=name+('.exe' if system=='windows' else '')
        request=urllib.request.Request(item['url'],headers={'User-Agent':'TutorService-verification'})
        data=urllib.request.urlopen(request,timeout=90).read()
        if hashlib.sha256(data).hexdigest()!=item['sha256']:raise RuntimeError('Verification tool checksum mismatch: '+name)
        # Extract exactly the binary, never execute an installer or archive paths.
        if system=='windows':
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                candidates=[n for n in archive.namelist() if Path(n).name==filename]
                if len(candidates)!=1:raise RuntimeError('Unexpected tool archive')
                binary=archive.read(candidates[0])
        else:
            with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as archive:
                candidates=[m for m in archive.getmembers() if m.isfile() and Path(m.name).name==filename]
                if len(candidates)!=1:raise RuntimeError('Unexpected tool archive')
                binary=archive.extractfile(candidates[0]).read()
        path=TARGET/filename;path.write_bytes(binary)
        if system=='linux':path.chmod(0o700)
        result=subprocess.run([str(path),'version'],capture_output=True,text=True,timeout=30)
        if result.returncode or settings['version'] not in result.stdout:raise RuntimeError('Installed tool version mismatch')
        print('Installed '+name+' '+settings['version']+'; archive SHA256 verified',flush=True)


if __name__=='__main__':main()
