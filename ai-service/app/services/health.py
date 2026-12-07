from fastapi import HTTPException


class HealthService:
    def __init__(self, repository, memory):
        self.repository = repository
        self.memory = memory

    async def ready(self):
        try:
            self.repository.check()
            if self.memory:
                await self.memory.recover()
                await self.memory.redis.ping()
        except Exception:
            raise HTTPException(503, detail='Service unavailable') from None
        return {'status': 'UP'}


async def model_status(tutor, settings):
    try:
        await tutor.check_model()
    except Exception:
        raise HTTPException(503, detail='Tutor unavailable') from None
    return {'status': 'UP', 'model': settings.ollama_model, 'digest': settings.ollama_model_digest,
            'numCtx': 4096, 'numPredict': 256, 'concurrency': 1}
