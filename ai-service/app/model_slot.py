"""Single-Compose-host model admission. Business execution fences remain in PostgreSQL."""
import asyncio
from contextlib import asynccontextmanager
import httpx


async def unload(client,url):
    # Fixed project models only; do not enumerate or unload unrelated models.
    requests=[('/api/generate',{'model':'gemma4:e2b','keep_alive':0}),('/api/embed',{'model':'bge-m3:latest','input':[],'truncate':False,'keep_alive':0})]
    for path,payload in requests:
        response=await client.post(url+path,json=payload)
        if response.status_code!=404:response.raise_for_status()


@asynccontextmanager
async def model_slot(url,path=''):
    if not path:
        yield
        return
    import fcntl
    handle=open(path,'a+b');acquired=False
    try:
        while not acquired:
            try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB);acquired=True
            except BlockingIOError:await asyncio.sleep(.1)
        async with httpx.AsyncClient(timeout=10,trust_env=False) as client:
            await unload(client,url)
            try:yield
            finally:
                # Finish unload before admitting the next model even during cancellation.
                cleanup=asyncio.create_task(unload(client,url))
                try:await asyncio.shield(cleanup)
                except asyncio.CancelledError:
                    await cleanup
                    raise
    finally:
        if acquired:fcntl.flock(handle,fcntl.LOCK_UN)
        handle.close()
