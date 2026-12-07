import pytest
from app.services.memory import window


def pair(q, a):
    return [{'role':'USER','content':q},{'role':'ASSISTANT','content':a}]


@pytest.mark.parametrize('rows,expected',[
    (pair('가'*100,'나'*101), []),
    (pair('old','old')+pair('middle','middle')+pair('new','new'), pair('middle','middle')+pair('new','new')),
    (pair('old','old')+pair('가'*100,'나'*100), pair('가'*100,'나'*100)),
])
def test_memory_window_keeps_complete_pairs_with_utf8_budget(rows, expected):
    assert window(rows)==expected
