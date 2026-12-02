"""Redis index revision 1: official Saver 0.6.0 JSON schemas, no destructive rebuild."""
VERSION = b'1:langgraph-checkpoint-redis:0.6.0'
KEY = 'tutor:checkpoint:schema'


async def ensure(saver, redis):
    installed = await redis.get(KEY)
    if installed is not None and installed != VERSION:
        raise RuntimeError('Checkpoint schema incompatible')
    await saver.asetup()
    await redis.set(KEY, VERSION, nx=True)
    if await redis.get(KEY) != VERSION:
        raise RuntimeError('Checkpoint schema incompatible')
