import asyncio
import base64
import io
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
import uuid
import httpx
import pytest
from fastapi import HTTPException
from pypdf import PdfWriter
from pypdf.generic import NameObject,DictionaryObject,DecodedStreamObject
from app.rag_parser import pages,chunks
from app.services.rag import Rag, MODEL, DIGEST
from app.schemas.rag import ParseInput, EmbedInput
from app.context import prepare,empty,Budget,rag_quotes,estimate
from app.services.tutor import Tutor
from app.core.config import ModelSettings
from app.schemas.tutor import Context
from langchain_core.messages import AIMessage


def pdf(text='Fraction addition',active=False,encrypted=False):
    writer=PdfWriter();page=writer.add_blank_page(width=595,height=842)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
    stream=DecodedStreamObject();stream.set_data(('BT /F1 12 Tf 50 700 Td ('+text+') Tj ET').encode())
    page[NameObject('/Contents')]=writer._add_object(stream)
    if active:writer._root_object[NameObject('/OpenAction')]=DictionaryObject({NameObject('/S'):NameObject('/JavaScript')})
    if encrypted:writer.encrypt('fixture-password')
    output=io.BytesIO();writer.write(output);return output.getvalue()


def test_pdf_text_page_and_active_encrypted_scan_rejection():
    assert 'Fraction' in pages(pdf(),'application/pdf')[0]
    for raw in (pdf(active=True),pdf(encrypted=True),pdf(text='')):
        with pytest.raises(ValueError):pages(raw,'application/pdf')


@pytest.mark.parametrize('raw,kind',[(b'\xff','text/plain'),(b'%PDF-1.7','text/plain'),(b'plain','application/pdf'),('목표는 분수입니다. 전화 010-1234-5678'.encode(),'text/plain'),(b'a'*131073,'text/plain'),(b'<script>','text/html')])
def test_invalid_private_and_oversized_documents(raw,kind):
    with pytest.raises((ValueError,UnicodeError)):pages(raw,kind)


def test_utf8_chunks_preserve_text_page_offsets_overlap_and_limits():
    text='분수 덧셈😀\n'+'통분은 분모를 같게 만듭니다. '*120
    rows=chunks([text,'두번째 페이지'])
    first=[r for r in rows if r['page']==1]
    assert len(first)>4
    assert all(r['body']==text[r['start']:r['end']] and len(r['body'].encode())<=500 for r in first)
    assert all(a['end']>b['start'] for a,b in zip(first,first[1:]))
    assert rows[-1]['page']==2 and [r['ordinal'] for r in rows]==list(range(1,len(rows)+1))
    with pytest.raises(ValueError):pages(b'a'*32769,'text/plain')


def test_rag_budget_and_forged_source_labels():
    docs=[{'id':str(uuid.uuid4()),'title':'자료','page':1,'body':'학습 내용 '*40} for _ in range(5)]
    _,history,summary,info=prepare(empty(),'현재 질문 '*30,rag=docs)
    selected=[d for d in docs if d['id'] in info['ragIds']]
    assert 0<len(selected)<5 and estimate(history,summary,'현재 질문 '*30,rag=rag_quotes(selected))<=Budget().input
    with pytest.raises(ValueError):Tutor.validate({'answer':'가짜 [자료99]','rag':selected})
    with pytest.raises(ValueError):Tutor.validate({'answer':'없는 자료 [자료1]','rag':[]})
    assert Tutor.validate({'answer':'학습 내용 [자료1]','rag':selected})['answer'].endswith('[자료1]')


def test_previous_summary_and_dialogue_labels_do_not_become_current_sources():
    async def scenario():
        captured=[]
        class Model:
            async def ainvoke(self,messages,config=None):
                captured.extend(m.content for m in messages)
                return AIMessage(content='자료 없이 일반적으로 설명합니다.',response_metadata={'prompt_eval_count':1,'eval_count':1})
        tutor=Tutor(ModelSettings());tutor.model=Model()
        await tutor.generate({'history':[Context(role='USER',content='예전 질문'),Context(role='ASSISTANT',content='예전 답 [자료4]')],'summary':'이전 요약 [자료9]','question':'현재 질문','memories':[],'rag':[]})
        assert '이전 요약 ' in captured and '예전 답 ' in captured
        assert not any('[자료4]' in text or '[자료9]' in text for text in captured)
        assert captured[-1]=='현재 질문'
    asyncio.run(scenario())


def test_isolated_parser_and_timeout_kill(monkeypatch):
    async def scenario():
        rag=Rag(SimpleNamespace())
        payload=ParseInput(contentBase64=base64.b64encode('분수 학습'.encode()).decode(),mediaType='text/plain')
        assert (await rag.parse(payload))['chunks'][0]['body']=='분수 학습'
        class Process:
            returncode=None
            communicate=AsyncMock(side_effect=TimeoutError())
            killed=False
            def kill(self):self.killed=True
            async def wait(self):self.returncode=-9
        process=Process()
        async def spawn(*a,**k):return process
        monkeypatch.setattr(asyncio,'create_subprocess_exec',spawn)
        with pytest.raises(HTTPException):await rag.parse(payload)
        assert process.killed and not rag.parsing
    asyncio.run(scenario())


@pytest.mark.parametrize('bad',['dimension','nan','zero','digest'])
def test_embed_disables_truncation_and_rejects_bad_vectors(monkeypatch,bad):
    async def scenario():
        def handler(request):
            if request.url.path=='/api/tags':return httpx.Response(200,json={'models':[{'name':MODEL,'digest':'bad' if bad=='digest' else DIGEST}]})
            if request.url.path=='/api/show':return httpx.Response(200,json={'model_info':{'bert.context_length':8192}})
            data=json.loads(request.content);assert data['truncate'] is False
            values=([0.0]*1024 if bad=='zero' else [0.1]*1023 if bad=='dimension' else [0.1]*1024)
            if bad=='nan':return httpx.Response(200,content=b'{"embeddings":[[NaN]]}')
            return httpx.Response(200,json={'embeddings':[values]})
        original=httpx.AsyncClient
        monkeypatch.setattr(httpx,'AsyncClient',lambda **kwargs:original(transport=httpx.MockTransport(handler)))
        rag=Rag(SimpleNamespace(rag_ollama_url='http://fixture'))
        with pytest.raises(HTTPException):await rag.embed(EmbedInput(texts=['분수']))
        assert not rag.busy
    asyncio.run(scenario())
