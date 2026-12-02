"""Evidence-only initial extraction: explicit student sentences, never inferred diagnoses."""
import re
from typing import TypedDict
from langgraph.graph import START,END,StateGraph

PRIVATE=re.compile(r'주민|비밀번호|password|token|메일|주소|전화|카톡|연락처|건강|치료|질병|복용|성격|병력|진단|우울|adhd|자해|성생활|종교|정치|성적.?지향|생년|생일|https?://|@|\d{3}[- ]?\d{3,4}[- ]?\d{4}|\d{6}[- ]?[1-4]\d{6}',re.I)
TOPICS=('약분','통분','그래프','방정식','확률','함수','분수','학습','연습','복습','단원')


def extract(sources):
    candidates=[]
    for source in sources:
        raw=source['body']
        if not raw or PRIVATE.search(raw):continue
        selected={}
        for sentence in re.split(r'(?<=[.!?。])\s+|\n+',raw):
            value=sentence.strip()
            if not value or len(value.encode())>360:continue
            kind=('GOAL' if '목표' in value else 'PREFERENCE' if '선호' in value else
                  'WEAKNESS' if any(w in value for w in ('어렵','어려','모르')) and any(w in value for w in TOPICS) else
                  'PROGRESS' if any(w in value for w in ('완료','마쳤','끝냈')) and any(w in value for w in TOPICS) else None)
            if kind:selected[kind]={'sourceId':source['sourceId'],'type':kind,'value':value}
        candidates.extend(selected.values())
    return candidates


class State(TypedDict):
    sources:list[dict]
    candidates:list[dict]


def graph():
    builder=StateGraph(State)
    builder.add_node('extract',lambda state:{'candidates':extract(state['sources'])})
    builder.add_edge(START,'extract');builder.add_edge('extract',END)
    return builder.compile()
