import asyncio
import importlib.util
import tempfile
import pytest
from app import model_slot as slots


def test_disabled_model_slot_does_not_touch_host_models(monkeypatch):
    async def fail(*a):raise AssertionError('Host model must not be touched')
    monkeypatch.setattr(slots,'unload',fail)
    async def scenario():
        async with slots.model_slot('http://unused'):pass
    asyncio.run(scenario())


@pytest.mark.skipif(importlib.util.find_spec('fcntl') is None,reason='Linux Compose lock tested by CI; Windows host has no flock')
def test_lock_serializes_and_releases_after_cancellation(monkeypatch):
    async def noop(*a):pass
    monkeypatch.setattr(slots,'unload',noop)
    async def scenario(path):
        entered=asyncio.Event();release=asyncio.Event();second_entered=asyncio.Event()
        async def first():
            async with slots.model_slot('http://unused',path):
                entered.set();await release.wait()
        async def second():
            async with slots.model_slot('http://unused',path):second_entered.set()
        a=asyncio.create_task(first());await entered.wait();b=asyncio.create_task(second())
        await asyncio.sleep(.02);assert not second_entered.is_set()
        a.cancel()
        with pytest.raises(asyncio.CancelledError):await a
        await asyncio.wait_for(b,1);assert second_entered.is_set()
    with tempfile.TemporaryDirectory() as path:asyncio.run(scenario(path+'/lock'))
