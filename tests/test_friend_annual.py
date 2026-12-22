from __future__ import annotations

from datetime import datetime
import json
import threading
import time

import pytest

from app.friends.export import render_html
from app.friends.history import FriendStore, FriendTasks, TZ
from app.friends.summary import build_summary
from app.napcat.client import NativeError


def stamp(text):
    return int(datetime.fromisoformat(text).replace(tzinfo=TZ).timestamp())


def raw(ident, text_time, sender='100', text='消息', *, uid='u_friend', chat_type=1):
    return {
        'msgId': str(ident), 'msgSeq': str(ident), 'msgTime': str(stamp(text_time)),
        'peerUid': uid, 'chatType': chat_type, 'senderUin': sender,
        'senderUid': 'u_self' if sender == '100' else uid,
        'sendNickName': '我' if sender == '100' else '好友',
        'elements': [{'textElement': {'content': text}}],
    }


class FakeClient:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def status(self):
        return {'account': {'uin': '100', 'nick': '我', 'online': True}}

    def query(self, op, account, **params):
        if op == 'friends':
            return [{'id': '200', 'uid': 'u_friend', 'nickname': '昵称', 'remark': '好友'}]
        assert op == 'friendHistory'
        assert account == '100'
        self.calls.append(params)
        messages = {}
        for value in self.pages.values():
            if isinstance(value, dict):
                for row in value.get('msgList', []):
                    messages[str(row['msgId'])] = row
        start, end = params['start'], params['end']
        cursor = int(params.get('cursor') or 0)
        ascending = params.get('ascending') is True
        if params.get('mode') == 'seq':
            rows = [row for row in messages.values() if not cursor or int(row['msgSeq']) <= cursor]
            rows.sort(key=lambda row: (int(row['msgTime']), int(row['msgSeq']), str(row['msgId'])))
            return {'result': 0, 'msgList': rows[-params['count']:]}
        rows = [row for row in messages.values()
                if start <= int(row['msgTime']) <= end and (not cursor or int(row['msgSeq']) <= cursor)]
        rows.sort(key=lambda row: (int(row['msgTime']), int(row['msgSeq']), str(row['msgId'])),
                  reverse=not ascending)
        return {'result': 0, 'msgList': rows[:params['count']]}


class FakeRuntime:
    def __init__(self, root, client):
        self.root = root
        self.client = client


@pytest.fixture(autouse=True)
def fast_friend_waits(monkeypatch):
    monkeypatch.setattr(FriendTasks, '_wait', lambda self, seconds: None)


def create(store, year=2025):
    return store.create(account='100', friend_uid='u_friend', friend_uin='200',
                        friend_name='好友', self_name='我', year=year)


def test_capture_year_boundary_deduplicates_and_reuses_task(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    after = raw(6, '2026-01-01T00:00:00', text='下一年')
    newest = raw(5, '2025-12-31T23:59:59', text='年内最后')
    middle = raw(4, '2025-06-01T12:00:00', text='年中')
    first = raw(3, '2025-01-01T00:00:00', text='年内第一')
    before = raw(2, '2024-12-31T23:59:59', text='上一年')
    client = FakeClient({
        '': {'result': 0, 'msgList': [after, newest]},
        '5': {'result': 0, 'msgList': [newest, middle]},
        '4': {'result': 0, 'msgList': [middle, first]},
        '3': {'result': 0, 'msgList': [first, before]},
    })
    tasks = FriendTasks(FakeRuntime(tmp_path, client))
    tasks.store = store
    finished = tasks._capture(state['id'])
    assert finished['status'] == 'complete'
    assert finished['messages'] == 3
    assert [row['msgId'] for row in store.raw_messages(state['id'])] == ['3', '4', '5']
    assert store.create(account='100', friend_uid='u_friend', friend_uin='200',
                        friend_name='新备注', self_name='我', year=2025)['id'] == state['id']


def test_empty_history_is_complete_and_zero_message_report_works(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    tasks = FriendTasks(FakeRuntime(tmp_path, FakeClient({'': {'result': 0, 'msgList': []}})))
    tasks.store = store
    assert tasks._capture(state['id'])['messages'] == 0
    summary = build_summary([], store.get(state['id']), word_cutter=lambda text: text.split())
    assert summary['overview']['messages'] == 0
    assert summary['overview']['longestStreak']['days'] == 0
    assert summary['moments']['first'] is None
    assert '0 条非系统消息' in summary['relationship']['text']


def test_pause_saves_cursor_and_resume_continues(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    newest = raw(5, '2025-12-31T23:59:59')
    first = raw(3, '2025-01-01T00:00:00')
    before = raw(2, '2024-12-31T23:59:59')
    entered = threading.Event()
    release = threading.Event()

    class BlockingClient(FakeClient):
        def query(self, op, account, **params):
            if params.get('cursor') == '5':
                entered.set()
                assert release.wait(5)
            return super().query(op, account, **params)

    client = BlockingClient({
        '': {'result': 0, 'msgList': [newest]},
        '5': {'result': 0, 'msgList': [newest, first]},
        '3': {'result': 0, 'msgList': [first, before]},
    })
    tasks = FriendTasks(FakeRuntime(tmp_path, client))
    tasks.store = store
    tasks.start(state['id'])
    assert entered.wait(5)
    tasks.pause(state['id'])
    release.set()
    tasks.thread.join(5)
    assert store.get(state['id'])['status'] == 'paused'
    assert store.get(state['id'])['cursor'] == '2'
    tasks.cancel = threading.Event()
    tasks._capture(state['id'])
    assert store.get(state['id'])['status'] == 'complete'
    assert store.get(state['id'])['messages'] == 2


def test_native_failure_retries_with_smaller_pages_without_losing_cursor(tmp_path, monkeypatch):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    newest = raw(5, '2025-12-31T23:59:59')
    first = raw(3, '2025-01-01T00:00:00')
    before = raw(2, '2024-12-31T23:59:59')

    class RetryClient(FakeClient):
        failures = 0

        def query(self, op, account, **params):
            if params.get('cursor') == '5' and self.failures < 3:
                self.failures += 1
                self.calls.append(params)
                raise NativeError('QQ 历史查询未完成（代码 2001005），保留断点')
            return super().query(op, account, **params)

    client = RetryClient({
        '': {'result': 0, 'msgList': [newest]},
        '5': {'result': 0, 'msgList': [newest, first]},
        '3': {'result': 0, 'msgList': [first, before]},
    })
    tasks = FriendTasks(FakeRuntime(tmp_path, client))
    tasks.store = store
    delays = []
    monkeypatch.setattr(tasks, '_wait', delays.append)
    finished = tasks._capture(state['id'])
    assert finished['status'] == 'complete'
    assert finished['messages'] == 2
    assert [call['count'] for call in client.calls[:5]] == [500, 500, 250, 125, 100]
    assert delays[:3] == [3, 6, 12]


def test_wrong_conversation_is_rejected_without_saving(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    tasks = FriendTasks(FakeRuntime(tmp_path, FakeClient({
        '': {'result': 0, 'msgList': [raw(5, '2025-01-01T00:00:00', uid='someone_else')]},
    })))
    tasks.store = store
    tasks._run(state['id'])
    saved = store.get(state['id'])
    assert saved['status'] == 'paused'
    assert saved['messages'] == 0
    assert '会话' in saved['error']


def test_inclusive_cursor_stops_after_independent_edge_verification(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    repeated = [raw(1000 + index, '2025-06-01T12:00:00') for index in range(500)]
    client = FakeClient({'': {'result': 0, 'msgList': repeated}})
    tasks = FriendTasks(FakeRuntime(tmp_path, client))
    tasks.store = store
    finished = tasks._capture(state['id'])
    assert finished['status'] == 'complete'
    assert finished['messages'] == 500
    assert any(call.get('ascending') is True for call in client.calls)
    assert any(call.get('ascending') is False for call in client.calls)


def test_zero_sequence_messages_are_saved_without_stalling_pagination(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    repeated = [raw(1000 + index, '2025-06-01T12:00:00') for index in range(500)]
    zero_sequence = raw(2000, '2025-06-02T12:00:00')
    zero_sequence['msgSeq'] = '0'
    client = FakeClient({'': {'result': 0, 'msgList': [zero_sequence, *repeated]}})
    tasks = FriendTasks(FakeRuntime(tmp_path, client))
    tasks.store = store
    finished = tasks._capture(state['id'])
    assert finished['status'] == 'complete'
    assert finished['messages'] == 501
    assert '2000' in [row['msgId'] for row in store.raw_messages(state['id'])]
    assert any(call.get('mode') == 'seq' and call.get('cursor') == '1001' for call in client.calls)
    summary = build_summary(store.raw_messages(state['id']), store.get(state['id']), word_cutter=lambda text: text.split())
    assert summary['overview']['messages'] == 501


def test_edge_verification_recovers_older_gap_instead_of_retrying_forever(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    rows = [raw(index + 1, '2025-06-01T12:00:00') for index in range(1200)]
    base = stamp('2025-06-01T12:00:00')
    for index, row in enumerate(rows):
        row['msgTime'] = str(base + index)

    class RepeatedBoundaryClient(FakeClient):
        def query(self, op, account, **params):
            if params.get('mode') == 'seq':
                cursor = str(params['cursor'])
                boundary = next(row for row in rows if row['msgSeq'] == cursor)
                self.calls.append(params)
                return {'result': 0, 'msgList': [boundary]}
            return super().query(op, account, **params)

    tasks = FriendTasks(FakeRuntime(tmp_path, RepeatedBoundaryClient({'': {'result': 0, 'msgList': rows}})))
    tasks.store = store
    finished = tasks._capture(state['id'])
    assert finished['status'] == 'complete'
    assert finished['messages'] == 1200
    assert len(store.raw_messages(state['id'])) == 1200


def test_incomplete_edge_is_never_marked_complete(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    older = raw(3, '2025-12-30T09:00:00')

    class MissingEdgeClient(FakeClient):
        def query(self, op, account, **params):
            if op == 'friendHistory' and not params.get('ascending'):
                self.calls.append(params)
                return {'result': 0, 'msgList': []}
            return super().query(op, account, **params)

    tasks = FriendTasks(FakeRuntime(tmp_path, MissingEdgeClient({'': {'result': 0, 'msgList': [older]}})))
    tasks.store = store
    tasks._run(state['id'])
    saved = store.get(state['id'])
    assert saved['status'] == 'paused'
    assert saved['hasSummary'] is False
    assert '回查发现缺失' in saved['error']


def test_old_task_upgrade_preserves_messages_and_requires_full_recapture(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    store.save_page(state['id'], [raw(5, '2025-12-31T23:59:59')], 'old-message-id')
    store.save_summary(state['id'], {'stale': True})
    with store.connect() as db:
        db.execute('UPDATE friend_tasks SET capture_version=1,status="complete" WHERE id=?', (state['id'],))
    tasks = FriendTasks(FakeRuntime(tmp_path, FakeClient({})))
    tasks.store = store
    tasks.store.recover()
    upgraded = store.get(state['id'])
    assert upgraded['status'] == 'paused'
    assert upgraded['messages'] == 1
    assert upgraded['cursor'] == '0'
    assert upgraded['range_end'] == upgraded['end']
    assert upgraded['hasSummary'] is False


def test_ready_task_update_preserves_messages_and_invalidates_old_summary(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    store.save_page(state['id'], [raw(5, '2025-12-31T23:59:59')], '5')
    store.save_summary(state['id'], {'stale': True})
    store.update(state['id'], status='complete', range_end=state['start'] - 1)
    restarted = store.restart(state['id'])
    assert restarted['status'] == 'paused'
    assert restarted['messages'] == 1
    assert restarted['range_end'] == restarted['end']
    assert restarted['cursor'] == '0'
    assert restarted['hasSummary'] is False


def test_progress_tracks_scanned_weeks_even_when_no_messages_arrive(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    middle = state['start'] + (state['end'] - state['start']) // 2
    store.update(state['id'], range_end=state['end'] - (state['end'] - state['start']) // 2)
    assert .49 < store.get(state['id'])['progress'] < .51
    store.update(state['id'], range_end=middle)
    assert store.get(state['id'])['progress'] > 0


def test_precise_two_person_statistics_and_relationship_rules(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    rows = [
        raw(1, '2025-01-01T09:00:00', '100', '一起 加油'),
        raw(2, '2025-01-01T09:10:00', '200', '一起 加油'),
        raw(3, '2025-01-02T10:00:00', '100', '一起 加油'),
        raw(4, '2025-01-02T10:05:00', '200', '好 好'),
        raw(5, '2025-01-03T10:00:00', '100', '今天 见'),
        raw(6, '2025-01-03T10:10:00', '100', '私密原句 只留本机'),
        raw(7, '2025-02-01T00:30:00', '200', '晚安'),
    ]
    summary = build_summary(rows, state, word_cutter=lambda text: text.split())
    assert summary['overview']['messages'] == 7
    assert summary['overview']['chatDays'] == 4
    assert summary['overview']['bothActiveDays'] == 2
    assert summary['overview']['longestStreak'] == {'days': 3, 'start': '2025-01-01', 'end': '2025-01-03'}
    assert summary['overview']['nightMessages'] == 1
    assert [row['messages'] for row in summary['participants']] == [4, 3]
    assert [row['share'] for row in summary['participants']] == [57.1, 42.9]
    assert summary['participants'][1]['medianReplySeconds'] == 450
    assert summary['participants'][0]['initiations'] == 3
    assert summary['participants'][1]['initiations'] == 1
    assert summary['interaction']['turns'] == 5
    assert summary['interaction']['replies'] == 2
    assert summary['interaction']['replyRate'] == 40.0
    assert summary['relationship']['balance'] == 75.0
    assert summary['monthly'][0]['total'] == 6
    assert summary['monthly'][1]['total'] == 1
    assert summary['moments']['first']['text'] == '一起 加油'
    assert summary['moments']['last']['text'] == '晚安'
    assert summary['moments']['peakDay'] == {'date': '2025-01-01', 'count': 2}
    together = next(row for row in summary['content']['words'] if row['text'] == '一起')
    assert together['count'] == 3
    assert together['self'] == 2
    assert together['friend'] == 1
    repeated = summary['content']['repeated'][0]
    assert repeated['text'] == '一起 加油'
    assert repeated['count'] == 3
    assert repeated['self'] == 2
    assert repeated['friend'] == 1
    assert '现实关系' in summary['relationship']['disclaimer']


def test_export_can_omit_quotes_and_escapes_private_text(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    state['self_name'] = '</script><script>alert(1)</script>'
    rows = [raw(1, '2025-01-01T09:00:00', '100', '公开开头'),
            raw(2, '2025-01-02T09:00:00', '200', '私密原句 只留本机'),
            raw(3, '2025-01-03T09:00:00', '100', '公开结尾')]
    summary = build_summary(rows, state, word_cutter=lambda text: text.split())
    summary['content']['repeated'] = [{'text': '重复原句 不得默认导出', 'count': 3}]
    private = render_html(summary, include_quotes=False)
    for text in ('公开开头', '公开结尾', '私密原句 只留本机', '重复原句 不得默认导出'):
        assert text not in private
    assert '</script><script>alert(1)</script>' not in private
    public = render_html(summary, include_quotes=True)
    for text in ('公开开头', '公开结尾', '私密原句 只留本机', '重复原句 不得默认导出'):
        assert text in public
    assert public.count('<section class="page') == 34


def test_friend_api_end_to_end_with_synthetic_empty_history(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.friends import router

    fake = FakeClient({'': {'result': 0, 'msgList': []}})
    runtime = FakeRuntime(tmp_path, fake)
    tasks = FriendTasks(runtime)
    app = FastAPI()
    app.state.napcat = runtime
    app.state.friend_tasks = tasks
    app.include_router(router)
    with TestClient(app) as http:
        listed = http.get('/api/friends/list')
        assert listed.status_code == 200
        created = http.post('/api/friends/tasks', json={
            'id': '200', 'uid': 'u_friend', 'name': '好友', 'year': 2025,
        })
        assert created.status_code == 200, created.text
        ident = created.json()['id']
        thread = tasks.thread
        assert thread is not None
        thread.join(30)
        assert not thread.is_alive(), '好友空历史读取未在 30 秒内完成'
        assert http.get(f'/api/friends/tasks/{ident}').json()['status'] == 'complete'
        summary = http.post(f'/api/friends/tasks/{ident}/summary')
        assert summary.status_code == 200
        assert summary.json()['overview']['messages'] == 0
        exported = http.get(f'/api/friends/tasks/{ident}/summary/export?quotes=false')
        assert exported.status_code == 200
        assert exported.headers['content-type'].startswith('text/html')
        assert '双人年度报告' in exported.text
        assert 'attachment' in exported.headers['content-disposition']
    tasks.close()


def test_long_form_insights_include_topics_personality_stages_and_nudges(tmp_path):
    store = FriendStore(tmp_path / 'friends.sqlite3')
    state = create(store)
    rows = [
        raw(1, '2025-01-01T09:00:00', '100', '今天 一起 加油'),
        raw(2, '2025-01-01T09:01:00', '200', '一起 加油'),
        raw(3, '2025-02-01T22:00:00', '100', '晚安 今天 开心'),
        raw(4, '2025-02-01T22:02:00', '200', '晚安'),
        raw(5, '2025-03-01T12:00:00', '100', '游戏 原神 抽卡'),
        raw(6, '2025-03-01T12:01:00', '200', '游戏 一起'),
        raw(7, '2025-04-01T00:30:00', '100', '今天 工作 项目'),
    ]
    nudge = raw(8, '2025-04-01T00:31:00', '100', '')
    nudge['elements'] = [{'grayTipElement': {'subElementType': 17, 'jsonGrayTipElement': {'jsonStr': json.dumps({
        'items': [
            {'type': 'qq', 'uid': 'u_self', 'text': '我'},
            {'type': 'img', 'src': 'nudgeaction'},
            {'type': 'nor', 'txt': '戳了戳'},
            {'type': 'qq', 'uid': 'u_friend', 'text': '好友'},
        ],
    }, ensure_ascii=False)}}}]
    rows.append(nudge)
    summary = build_summary(rows, state, word_cutter=lambda text: text.split())
    assert summary['summaryVersion'] == 2
    assert len(summary['personality']) == 2
    assert all(len(person['traits']) == 5 for person in summary['personality'])
    assert all('evidence' in trait for person in summary['personality'] for trait in person['traits'])
    assert summary['nudges']['total'] == 1
    assert summary['nudges']['self'] == 1
    assert summary['nudges']['verbs'] == [{'text': '戳了戳', 'count': 1}]
    assert {'游戏与娱乐', '生活与日常', '学习与工作'} <= {topic['name'] for topic in summary['topics']}
    assert len(summary['relationship']['stages']) == 4
    assert summary['moments']['longestSession']['messages'] >= 2
    assert summary['moments']['specialDays']
    assert summary['topicTimeline'][2]['name'] == '游戏与娱乐'
    html = render_html(summary, include_quotes=True)
    assert html.count('<section class="page') == 34
    assert html.count('<option value=') == 34
    assert 'data-word="一起"' in html
    assert '点一个词，看看它的使用次数' in html
    assert '戳一下，拍一下' in html
    assert '消息最多的一天' in html
    assert '→︎' not in html
    assert "button.dataset.sample?'\\n'+button.dataset.sample" in html
