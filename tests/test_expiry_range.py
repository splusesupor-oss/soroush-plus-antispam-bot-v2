import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from modules import group_expiry as expiry
from modules.group_dispatch import classify_priority, PRIORITY_ADMIN
from handlers import group_expiry_handler as handler

@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(expiry, 'FILE', tmp_path / 'expiry.json')
    monkeypatch.setattr(expiry, '_cache', None)
    monkeypatch.setattr(expiry, '_cache_mtime', None)

@pytest.mark.parametrize('days', range(1, 41))
def test_all_durations_in_persian_arabic_and_latin(days):
    for digits in ('0123456789', '۰۱۲۳۴۵۶۷۸۹', '٠١٢٣٤٥٦٧٨٩'):
        text = str(days).translate(str.maketrans('0123456789', digits)) + ' روز'
        assert expiry.match_command(text) == text
        assert expiry.duration_days(text) == days
        assert classify_priority(text)[0] == PRIORITY_ADMIN
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        result = expiry.set_expiry(-1000000000101, text, now=now)
        assert result['expires_at'] == now + timedelta(days=days)

@pytest.mark.parametrize('text', ['0 روز', '۴۱ روز', '100 روز', '-1 روز', '۱ روز دیگر', 'ثبت 30 روز', '3روز', '1.5 روز', 'روز ۱'])
def test_out_of_range_and_noncommands_do_not_match(text):
    assert expiry.match_command(text) is None
    assert expiry.duration_days(text) is None

@pytest.mark.parametrize('text,days', [('۵ روز',5), ('یک هفته',7), ('دو هفته',14), ('یک ماه',29)])
def test_legacy_commands_unchanged(text, days):
    assert expiry.duration_days(text) == days


def test_only_global_owner_sets_expiry(monkeypatch):
    monkeypatch.setattr(handler, 'is_global_owner', lambda sender: getattr(sender, 'id', None) == 123)
    class Event:
        def __init__(self): self.messages = []
        async def get_chat(self): return SimpleNamespace(title='تست')
        async def reply(self, text, **kwargs): self.messages.append(text)
    async def run():
        unauthorized = Event()
        assert await handler.handle(None, unauthorized, -1000000000101, SimpleNamespace(id=456), '۳۰ روز')
        assert not expiry.has_expiry(-1000000000101)
        owner = Event()
        assert await handler.handle(None, owner, -1000000000101, SimpleNamespace(id=123), '30 روز')
        assert expiry.get_record(-1000000000101)['days'] == 30
        assert owner.messages
    asyncio.run(run())
