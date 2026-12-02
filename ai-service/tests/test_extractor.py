import asyncio
import uuid
import httpx
import pytest
from app.extractor import extract,graph
from app.memory_worker import MemoryWorker,Settings
from app.context import empty,prepare,Budget,estimate,memory_quotes


def source(text):return {'sourceId':str(uuid.uuid4()),'body':text}


def test_extraction_is_exact_student_evidence_through_langgraph():
    rows=[source('목표는 분수 이해입니다.\n힌트로 학습하는 것을 선호합니다.\n통분이 어려워요.\n분수 단원 복습을 완료했습니다.')]
    result=graph().invoke({'sources':rows,'candidates':[]})['candidates']
    assert {r['type'] for r in result}=={'GOAL','PREFERENCE','WEAKNESS','PROGRESS'}
    assert all(r['value'] in rows[0]['body'] and r['sourceId']==rows[0]['sourceId'] for r in result)
    assert not extract([source('학생은 부주의하고 수학 능력이 낮다고 추정됩니다.')])


@pytest.mark.parametrize('text',['목표는 분수입니다. 전화 010-1234-5678','건강 치료 목표','성격 분석 목표','목표는 복습입니다. abc@example.com','목표는 '+ '가'*120])
def test_private_or_oversized_source_is_not_extracted(text):
    assert extract([source(text)])==[]


def test_memory_quotes_use_budget_without_silently_truncating_current_question():
    rows=[{'id':str(uuid.uuid4()),'type':'GOAL','value':'학습 목표 '+ '가'*90,'revision':1} for _ in range(3)]
    question='현재 질문 '+ '나'*350
    _,history,summary,info=prepare(empty(),question,memories=rows)
    selected=[r for r in rows if r['id'] in info['memoryIds']]
    assert len(selected)<3
    assert estimate(history,summary,question,memory_quotes(selected))==info['after']<=Budget().input


def test_worker_retries_identical_fenced_completion_after_lost_ack():
    asyncio.run(retry_scenario())


async def retry_scenario():
    worker=MemoryWorker(Settings(ai_memory_worker_jwt_key='ab'*32));calls=[]
    async def rpc(path,data):
        calls.append((path,data))
        if path.endswith('/stage'):return httpx.Response(204)
        if len(calls)==2:raise httpx.ReadTimeout('lost completion ACK')
        return httpx.Response(200)
    worker.rpc=rpc
    try:
        job={'id':str(uuid.uuid4()),'sources':[source('목표는 분수입니다.')],'attempt':1,'fence':3,'epoch':2}
        await worker.process(job)
        assert calls[1]==calls[2]
        assert calls[0][1]['candidates'][0]['type']=='GOAL'
    finally:await worker.http.aclose()
