from uuid import uuid4
import pytest
from pydantic import ValidationError
from app.schemas.graph import Snapshot, Lookup, Edge, validate_dag, IDS
from app.context import prepare,empty,Budget,graph_quotes,estimate
from app.schemas.tutor import GraphQuote


def test_cycle_and_untrusted_concept_rejected():
    for edges in ([Edge(before='fraction',after='fraction')],[Edge(before='fraction',after='unknown')],[Edge(before='fraction',after='division'),Edge(before='division',after='fraction')]):
        with pytest.raises(ValueError):validate_dag(edges)
    validate_dag([Edge(before='fraction',after='common-denominator')])


def test_projection_shape_tombstone_and_fixed_schema():
    base=dict(kind='DOCUMENT',entityId=uuid4(),version=1,token=uuid4(),active=False)
    assert Snapshot(**base).key.startswith('DOCUMENT:')
    with pytest.raises(ValidationError):Snapshot(**base,chunks=[dict(id=uuid4(),revision=1,concepts=['fraction'])])
    with pytest.raises(ValidationError):Snapshot(**base,cypher='MATCH (n) DELETE n')
    with pytest.raises(ValidationError):Snapshot(**{**base,'kind':'CATALOG','active':True})
    with pytest.raises(ValidationError):Lookup(studentId=uuid4(),seeds=['unknown'],documentIds=[],observationIds=[],now=1)


def test_graph_context_trims_before_documents_and_question():
    path=dict(id='fraction',label='분수',depth=2,selfReportedDifficulty=True,confidence=.8)
    GraphQuote(**path)
    assert '본인 진술' in graph_quotes([path])
    budget=Budget(runtime=1900,output=512,safety=512)
    _,history,summary,info=prepare(empty(),'질문',budget,graph=[path]*5)
    assert info['after']<=budget.input and len(info['graphIds'])<5
    assert estimate(history,summary,'질문',graph=graph_quotes([path]*len(info['graphIds'])))==info['after']
    with pytest.raises(ValidationError):GraphQuote(**{**path,'depth':3})
    with pytest.raises(ValidationError):GraphQuote(**{**path,'confidence':float('nan')})


def test_graph_is_quoted_human_context_and_counted_in_model_budget():
    import asyncio
    from langchain_core.messages import AIMessage,HumanMessage
    from app.services.tutor import Tutor
    from app.core.config import ModelSettings
    async def scenario():
        captured=[]
        class Model:
            async def ainvoke(self,messages,config=None):
                captured.extend(messages)
                return AIMessage(content='통분부터 연습해 보세요.',response_metadata={'prompt_eval_count':1,'eval_count':1})
        path=GraphQuote(id='common-denominator',label='통분',depth=1,selfReportedDifficulty=True,confidence=.8)
        tutor=Tutor(ModelSettings());tutor.model=Model()
        result=await tutor.generate(dict(question='덧셈을 설명해 주세요.',history=[],summary='',graph=[path]))
        assert isinstance(captured[1],HumanMessage) and '본인 진술' in captured[1].content and '통분' in captured[1].content
        assert captured[-1].content=='덧셈을 설명해 주세요.'
        assert result['usage']['estimatedTokens']==estimate([],'','덧셈을 설명해 주세요.',graph=graph_quotes([path.model_dump()]))
    asyncio.run(scenario())
