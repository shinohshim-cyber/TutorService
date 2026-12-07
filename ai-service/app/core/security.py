import hashlib
import hmac
from uuid import UUID
import jwt
from fastapi import HTTPException, Request


async def service_auth(request: Request):
    value = request.headers.get('authorization', '')
    raw = await request.body()
    limit=180000 if request.url.path in ('/internal/v1/ai/rag/parse','/internal/v1/ai/graph/project') else 16384
    if len(raw) > limit:
        raise HTTPException(413, detail='Request too large')
    try:
        if not value.startswith('Bearer ') or len(value) > 4096:
            raise ValueError()
        claims = jwt.decode(value[7:], bytes.fromhex(request.app.state.settings.ai_service_jwt_key), algorithms=['HS256'],
                            issuer='tutor-spring', audience='tutor-ai',
                            options={'require': ['exp', 'iat', 'nbf', 'jti', 'sub', 'scope', 'bodyHash']})
        UUID(claims['jti'])
        expected_scope = 'tutor:graph' if request.url.path.startswith('/internal/v1/ai/graph/') else 'tutor:rag' if request.url.path.startswith('/internal/v1/ai/rag/') else 'tutor:memory' if request.url.path.startswith('/internal/v1/ai/memory/') else 'tutor:generate'
        if claims['sub'] != 'tutor-backend' or claims['scope'] != expected_scope:
            raise ValueError()
        if not 0 < claims['exp'] - claims['iat'] <= 30 or claims['nbf'] != claims['iat']:
            raise ValueError()
        if not hmac.compare_digest(claims['bodyHash'], hashlib.sha256(raw).hexdigest()):
            raise ValueError()
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise HTTPException(401, detail='Unauthorized') from None
