"""Send explicit no-truncation flags even with the pinned Ollama client API."""
import json
import httpx


class NoTruncationTransport(httpx.AsyncBaseTransport):
    def __init__(self, inner=None):
        self.inner=inner or httpx.AsyncHTTPTransport()

    async def handle_async_request(self, request):
        if request.url.path=='/api/chat':
            data=json.loads(await request.aread())
            data.update(truncate=False,shift=False)
            headers={k:v for k,v in request.headers.items() if k.lower()!='content-length'}
            request=httpx.Request(request.method,request.url,headers=headers,json=data,extensions=request.extensions)
        return await self.inner.handle_async_request(request)

    async def aclose(self):
        await self.inner.aclose()
