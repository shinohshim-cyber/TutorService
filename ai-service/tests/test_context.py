import asyncio
import json
import uuid
import httpx
import pytest
from pydantic import ValidationError
from app.context import Budget,ContextLimit,SummaryFailure,empty,prepare,remember,flatten,render,estimate,compress
from app.services.tutor import Tutor
from app.schemas.tutor import TutorInput
from app.ollama_transport import NoTruncationTransport


def turn(n,question=None,answer='분모를 같게 맞춥니다.'):
    return {'question':question or f'가상 질문{n}?','answer':answer,'source':{'jobId':str(uuid.uuid4())},'seq':n}


@pytest.mark.parametrize('text',['한국어 질문','😀'*30,'a'*100,'가\n나\t다'])
def test_estimator_counts_utf8_and_framing(text):
    assert estimate([], '', text)-estimate([], '', '')==len(text.encode())+32


def test_budget_uses_runtime_model_output_thinking_and_safety():
    assert Budget(runtime=4096,model=2048,output=512,safety=256,thinking=128).input==1152
    with pytest.raises(ContextLimit):Budget(runtime=1024).admit('짧은 질문')
    with pytest.raises(ContextLimit):Budget().admit('가'*2000)


def test_window_current_question_and_complete_pairs():
    state=empty()
    for n in range(1,7):
        state,meta=remember(state,f'질문{n}?',f'답변{n}',uuid.uuid4(),n)
        assert len(flatten(state['turns']))<=10
    _,history,summary,info=prepare(state,'마지막 질문')
    assert len(history)<=8 and len(history)%2==0
    assert [m['role'] for m in history]==['USER','ASSISTANT']*(len(history)//2)
    assert meta['compressed'] and meta['sourceFrom']==1 and meta['sourceTo']==1
    assert info['after']<=Budget().input


def test_extractive_summary_preserves_goals_corrections_unresolved_and_lineage():
    rows=[turn(1,'목표는 분수 이해입니다. 정정: 힌트만 원합니다. 아직 약분이 어렵나요?')]
    first=compress(empty()['summary'],rows)
    assert {'goal','correction','unresolved'} <= {i['category'] for i in first['items']}
    assert all(i['text'] in rows[0]['question']+rows[0]['answer'] for i in first['items'])
    second=compress(first,[turn(2,'목표는 함수 이해입니다.')])
    assert second['revision']==2 and second['coveredThrough']==2
    assert second['lineageHash']!=first['lineageHash']
    assert next(i for i in second['items'] if i['category']=='goal')['text']=='목표는 함수 이해입니다.'


def test_large_context_compresses_before_4000_when_runtime_requires_it():
    state=empty();state['turns']=[turn(i,'가상 개념 질문입니다. '*10,'분모를 맞추는 설명입니다. '*10) for i in range(1,6)]
    _,history,summary,info=prepare(state,'현재 질문은 보존해 주세요.')
    assert info['before']>=4000 and info['after']<=Budget().input and info['after']<info['before']
    assert info['compressed']
    assert estimate(history,summary,'현재 질문은 보존해 주세요.')==info['after']


def test_4000_threshold_applies_even_with_larger_runtime_budget():
    state=empty();state['turns']=[turn(i,'가상 예제입니다. '*25,'가상 설명입니다. '*25) for i in range(1,5)]
    budget=Budget(runtime=8192)
    _,_,_,info=prepare(state,'현재 질문',budget)
    assert 4000<info['before']<budget.input and info['compressed']


def test_assistant_inference_cannot_replace_student_goal_or_correction():
    row=turn(1,'목표는 분수입니다.','목표는 함수입니다. 정정: 긴 설명을 원합니다.')
    summary=compress(empty()['summary'],[row])
    assert next(i for i in summary['items'] if i['category']=='goal')['text']=='목표는 분수입니다.'
    assert not any(i['category']=='correction' for i in summary['items'])


def test_small_profile_and_summary_failure_fall_back_without_fabrication():
    state=empty();state['turns']=[turn(n) for n in range(1,7)]
    def failed(*args):raise SummaryFailure()
    saved,history,summary,info=prepare(state,'질문',budget=Budget(runtime=2048,output=256,safety=256),summarizer=failed)
    assert info['fallback'] and saved['summary']==state['summary']
    assert estimate(history,summary,'질문')<=1536


def test_explicit_correction_discards_old_summary_and_recent_context():
    state=empty();state['turns']=[turn(1,'목표는 분수입니다.')]
    state['summary']=compress(state['summary'],[turn(0,'예전 목표는 소수입니다.')])
    updated,meta=remember(state,'정정: 목표는 함수입니다.','함수를 배우겠습니다.',uuid.uuid4(),2)
    assert meta['corrected'] and updated['summary']['items']==[]
    assert len(updated['turns'])==1 and '분수' not in json.dumps(updated,ensure_ascii=False)


@pytest.mark.parametrize('metadata',[
    {'prompt_eval_count':1001,'eval_count':40},
    {'prompt_eval_count':500,'eval_count':1025},
    {'prompt_eval_count':500,'eval_count':257},
])
def test_actual_usage_guard_rejects_underestimate_or_output_overrun(metadata):
    with pytest.raises(ContextLimit):Tutor.validate_usage(metadata,1000)


def test_usage_is_required_and_safe_usage_is_observable():
    with pytest.raises(ValueError):Tutor.validate_usage({},1000)
    assert Tutor.validate_usage({'prompt_eval_count':200,'eval_count':40},1000)['promptTokens']==200


def test_transport_disables_implicit_provider_truncation():
    async def scenario():
        captured=[]
        def handle(request):captured.append(json.loads(request.content));return httpx.Response(200,json={})
        async with httpx.AsyncClient(transport=NoTruncationTransport(httpx.MockTransport(handle))) as client:
            await client.post('http://fixture/api/chat',json={'messages':[],'truncate':True,'shift':True})
        assert captured[0]['truncate'] is False and captured[0]['shift'] is False
    asyncio.run(scenario())


def test_tool_or_unpaired_messages_are_rejected():
    body={'sessionId':uuid.uuid4(),'threadId':uuid.uuid4(),'turnId':uuid.uuid4(),'fence':1,'question':'질문'}
    for history in ([{'role':'TOOL','content':'untrusted'}],[{'role':'USER','content':'unpaired'}]):
        with pytest.raises(ValidationError):TutorInput(**body,history=history)
