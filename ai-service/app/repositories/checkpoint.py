"""Checkpoint SQL uses the caller's lifecycle transaction; never open/commit here."""
from sqlalchemy import text


class CheckpointRepository:
    async def guard(self, connection, job, request):
        return (await connection.execute(text('SELECT aichat.checkpoint_guard(:j,:w,:g,:a,:f)'),
            {'j':job,'w':request.workerId,'g':request.generation,'a':request.attempt,'f':request.fence})).scalar_one()

    async def stage(self, connection, job, request, checkpoint_json, answer_hash):
        await connection.execute(text('SELECT aichat.checkpoint_stage(:j,:w,:g,:a,:f,CAST(:c AS jsonb),:h)'),
            {'j':job,'w':request.workerId,'g':request.generation,'a':request.attempt,'f':request.fence,
             'c':checkpoint_json,'h':answer_hash})

    async def scope(self, connection, session):
        return (await connection.execute(text('SELECT aichat.checkpoint_scope(:s)'), {'s':session})).scalar_one()

    async def swept(self, connection, session):
        await connection.execute(text('SELECT aichat.checkpoint_swept(:s)'), {'s':session})

    async def sessions(self, connection):
        return (await connection.execute(text('SELECT aichat.checkpoint_sessions()'))).scalars().all()
