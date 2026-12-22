"""Durable friend-history capture with a conversation-specific local store."""
from __future__ import annotations

from datetime import datetime, time as daytime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3
import threading
import time
import uuid

from ..napcat.client import AccountChanged, Client, ConnectionError, LoginRequired, NativeError, page

TZ = timezone(timedelta(hours=8))
ACTIVE = ('queued', 'running', 'waiting')
READY = ('complete', 'complete_with_warnings')
UID = re.compile(r'^[A-Za-z0-9_-]{1,128}$')
PAGE_SIZE = 500
MAX_PAGES = 10000
SEGMENT_SECONDS = 7 * 86400
CAPTURE_VERSION = 2


def year_bounds(year, *, now=None):
    if type(year) is not int or not 2000 <= year <= datetime.now(TZ).year:
        raise ValueError('请选择有效的自然年份')
    first = datetime(year, 1, 1, tzinfo=TZ)
    last = datetime(year + 1, 1, 1, tzinfo=TZ)
    current = int(time.time() if now is None else now)
    return int(first.timestamp()), min(int(last.timestamp()) - 1, current)


class FriendStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                PRAGMA synchronous=FULL;
                CREATE TABLE IF NOT EXISTS friend_tasks(
                    id TEXT PRIMARY KEY, account TEXT NOT NULL, friend_uid TEXT NOT NULL,
                    friend_uin TEXT NOT NULL, friend_name TEXT NOT NULL, self_name TEXT NOT NULL,
                    year INTEGER NOT NULL, start INTEGER NOT NULL, end INTEGER NOT NULL,
                    status TEXT NOT NULL, message TEXT NOT NULL DEFAULT '',
                    cursor TEXT NOT NULL DEFAULT '0', range_end INTEGER,
                    capture_version INTEGER NOT NULL DEFAULT 2,
                    pages INTEGER NOT NULL DEFAULT 0,
                    oldest_ts INTEGER, error TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
                    summary TEXT, created INTEGER NOT NULL, updated INTEGER NOT NULL,
                    UNIQUE(account,friend_uid,year));
                CREATE TABLE IF NOT EXISTS friend_messages(
                    task_id TEXT NOT NULL REFERENCES friend_tasks(id) ON DELETE CASCADE,
                    id TEXT NOT NULL, seq TEXT NOT NULL, ts INTEGER NOT NULL, raw TEXT NOT NULL,
                    PRIMARY KEY(task_id,id));
                CREATE INDEX IF NOT EXISTS friend_message_times ON friend_messages(task_id,ts,id);
            ''')
            columns = {row['name'] for row in db.execute('PRAGMA table_info(friend_tasks)')}
            if 'range_end' not in columns:
                db.execute('ALTER TABLE friend_tasks ADD COLUMN range_end INTEGER')
            if 'capture_version' not in columns:
                db.execute('ALTER TABLE friend_tasks ADD COLUMN capture_version INTEGER NOT NULL DEFAULT 1')
            db.execute('UPDATE friend_tasks SET range_end=end WHERE range_end IS NULL')

    def connect(self):
        db = sqlite3.connect(self.path, timeout=60)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA busy_timeout=60000')
        return db

    @staticmethod
    def _state(row, db):
        if row is None:
            raise ValueError('找不到这份好友年度任务')
        value = dict(row)
        value.pop('summary', None)
        value['messages'] = db.execute(
            'SELECT COUNT(*) FROM friend_messages WHERE task_id=?', (row['id'],)).fetchone()[0]
        start, end = row['start'], row['end']
        if value['status'] in READY:
            value['progress'] = 1.0
        elif row['range_end'] is not None and end > start:
            value['progress'] = max(0.0, min(.99, (end - row['range_end']) / (end - start)))
        elif row['oldest_ts'] is not None and end > start:
            value['progress'] = max(0.0, min(.99, (end - row['oldest_ts']) / (end - start)))
        else:
            value['progress'] = 0.0
        value['hasSummary'] = bool(row['summary'])
        return value

    def create(self, *, account, friend_uid, friend_uin, friend_name, self_name, year):
        account, friend_uid, friend_uin = str(account), str(friend_uid), str(friend_uin)
        if not account.isascii() or not account.isdigit() or account == '0':
            raise ValueError('当前 QQ 账号无效')
        if not UID.fullmatch(friend_uid) or not friend_uin.isascii() or not friend_uin.isdigit():
            raise ValueError('好友标识无效，请刷新好友列表')
        start, end = year_bounds(year)
        now = int(time.time())
        with self.connect() as db:
            existing = db.execute(
                'SELECT * FROM friend_tasks WHERE account=? AND friend_uid=? AND year=?',
                (account, friend_uid, year)).fetchone()
            if existing:
                db.execute('UPDATE friend_tasks SET friend_name=?,self_name=?,updated=? WHERE id=?',
                           (str(friend_name)[:200], str(self_name)[:200], now, existing['id']))
                row = db.execute('SELECT * FROM friend_tasks WHERE id=?', (existing['id'],)).fetchone()
                return self._state(row, db)
            ident = uuid.uuid4().hex
            db.execute('''INSERT INTO friend_tasks(
                id,account,friend_uid,friend_uin,friend_name,self_name,year,start,end,range_end,
                capture_version,status,message,created,updated)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,'paused','任务已保存，可以开始读取',?,?)''',
                (ident, account, friend_uid, friend_uin, str(friend_name)[:200], str(self_name)[:200],
                 year, start, end, end, CAPTURE_VERSION, now, now))
            row = db.execute('SELECT * FROM friend_tasks WHERE id=?', (ident,)).fetchone()
            return self._state(row, db)

    def list(self):
        with self.connect() as db:
            rows = db.execute('SELECT * FROM friend_tasks ORDER BY created DESC').fetchall()
            return [self._state(row, db) for row in rows]

    def get(self, ident):
        if not isinstance(ident, str) or not re.fullmatch(r'[a-f0-9]{32}', ident):
            raise ValueError('好友年度任务标识无效')
        with self.connect() as db:
            row = db.execute('SELECT * FROM friend_tasks WHERE id=?', (ident,)).fetchone()
            return self._state(row, db)

    def update(self, ident, **values):
        allowed = {'status', 'message', 'cursor', 'range_end', 'oldest_ts', 'error', 'note'}
        unknown = set(values) - allowed
        if unknown:
            raise ValueError('不支持的好友任务字段')
        values['updated'] = int(time.time())
        assignments = ','.join(f'{key}=?' for key in values)
        with self.connect() as db:
            db.execute(f'UPDATE friend_tasks SET {assignments} WHERE id=?', (*values.values(), ident))

    def save_page(self, ident, records, cursor):
        now = int(time.time())
        with self.connect() as db:
            before = db.total_changes
            db.executemany('''INSERT OR IGNORE INTO friend_messages(task_id,id,seq,ts,raw)
                VALUES(?,?,?,?,?)''', (
                (ident, str(raw['msgId']), str(raw.get('msgSeq') or ''), int(raw['msgTime']),
                 json.dumps(raw, ensure_ascii=False, separators=(',', ':')))
                for raw in records))
            inserted = db.total_changes - before
            oldest = db.execute('SELECT MIN(ts) FROM friend_messages WHERE task_id=?', (ident,)).fetchone()[0]
            db.execute('''UPDATE friend_tasks SET cursor=?,pages=pages+1,oldest_ts=?,status='running',
                message='正在按周读取并保存好友私聊',error='',summary=NULL,updated=? WHERE id=?''',
                (cursor, oldest, now, ident))
            return inserted

    def raw_messages(self, ident):
        with self.connect() as db:
            rows = db.execute(
                'SELECT raw FROM friend_messages WHERE task_id=? ORDER BY ts,CAST(seq AS INTEGER),id',
                (ident,)).fetchall()
        return [json.loads(row['raw']) for row in rows]

    def save_summary(self, ident, summary):
        payload = json.dumps(summary, ensure_ascii=False, separators=(',', ':'))
        with self.connect() as db:
            db.execute('UPDATE friend_tasks SET summary=?,updated=? WHERE id=?',
                       (payload, int(time.time()), ident))

    def restart(self, ident):
        state = self.get(ident)
        start, end = year_bounds(state['year'])
        with self.connect() as db:
            db.execute('''UPDATE friend_tasks SET start=?,end=?,range_end=?,cursor='0',status='paused',
                message='准备从最新日期更新并重新复核记录',error='',note='',summary=NULL,updated=?
                WHERE id=?''', (start, end, end, int(time.time()), ident))
        return self.get(ident)

    def summary(self, ident):
        with self.connect() as db:
            row = db.execute('SELECT summary FROM friend_tasks WHERE id=?', (ident,)).fetchone()
        if row is None or not row['summary']:
            raise ValueError('这份好友年度报告还没有生成')
        return json.loads(row['summary'])

    def edge_records(self, ident, start, end):
        with self.connect() as db:
            rows = db.execute('''SELECT id,seq,ts FROM friend_messages
                WHERE task_id=? AND ts BETWEEN ? AND ?''', (ident, start, end)).fetchall()
        return {row['id']: (int(row['seq']), int(row['ts'])) for row in rows}

    def recover(self):
        with self.connect() as db:
            db.execute('''UPDATE friend_tasks SET status='paused',range_end=end,cursor='0',
                capture_version=2,summary=NULL,error='',note='',
                message='读取方式已升级，请继续读取以补全并复核整个年份'
                WHERE capture_version<2''')
            db.execute('''UPDATE friend_tasks SET status='paused',
                message='程序已重启，可以从已保存的位置继续读取'
                WHERE status IN ('queued','running','waiting')''')


class FriendTasks:
    def __init__(self, runtime):
        self.runtime = runtime
        self.store = FriendStore(runtime.root / 'friends.sqlite3')
        self.lock = threading.RLock()
        self.thread = None
        self.cancel = threading.Event()
        self.active = None
        self.store.recover()

    def start(self, ident):
        with self.lock:
            state = self.store.get(ident)
            if state['status'] in READY:
                return state
            if self.thread and self.thread.is_alive():
                raise ValueError('当前已有好友记录读取任务，请先暂停或等待完成')
            self.cancel = threading.Event()
            self.active = ident
            self.store.update(ident, status='queued', message='准备读取好友私聊', error='')
            self.thread = threading.Thread(target=self._run, args=(ident,), name='friend-history', daemon=True)
            self.thread.start()
            return self.store.get(ident)

    def pause(self, ident):
        with self.lock:
            if self.active == ident and self.thread and self.thread.is_alive():
                self.cancel.set()
            else:
                self.store.update(ident, status='paused', message='已暂停，已保存的消息可以继续读取')
            return self.store.get(ident)

    def close(self):
        self.cancel.set()
        if self.thread:
            self.thread.join(timeout=5)

    def _check(self, state):
        if self.cancel.is_set():
            raise InterruptedError()
        login = self.runtime.client.status().get('account') or {}
        if login.get('online') is False or not login.get('uin') or str(login.get('uin')) == '0':
            raise LoginRequired('QQ 尚未登录，请登录后继续读取')
        if str(login.get('uin')) != state['account']:
            raise AccountChanged('登录账号已更换，此好友任务只能由原账号继续')

    def _wait(self, seconds):
        if self.cancel.wait(seconds):
            raise InterruptedError()

    def _request(self, state, start, end, cursor='0', *, ascending=False, mode=None):
        count = PAGE_SIZE
        for attempt in range(5):
            self._check(state)
            params = dict(uid=state['friend_uid'], count=count, start=start, end=end,
                          cursor=str(cursor), ascending=ascending)
            if mode:
                params['mode'] = mode
            try:
                return page(self.runtime.client.query('friendHistory', state['account'], **params))
            except NativeError:
                if attempt == 4:
                    raise
                count = max(100, count // 2)
                self.store.update(state['id'], status='waiting',
                                  message=f'QQ 查询未完成，正在缩小到每页 {count} 条并冷却重试', error='')
                self._wait(min(60, 3 * 2 ** attempt))
        raise NativeError('历史查询重试耗尽')

    @staticmethod
    def _validate(messages, state, start, end, cursor='0', *, bounded=True):
        result = []
        cursor = int(cursor or 0)
        for raw in messages:
            try:
                ident, seq, stamp = str(raw['msgId']), int(raw['msgSeq']), int(raw['msgTime'])
                if (not ident.isascii() or not ident.isdigit() or int(ident) <= 0 or seq < 0
                        or (bounded and not start <= stamp <= end) or (cursor and seq > cursor)
                        or str(raw.get('peerUid')) != state['friend_uid'] or int(raw.get('chatType')) != 1):
                    raise ValueError
                result.append((ident, seq, stamp, raw))
            except (KeyError, TypeError, ValueError):
                raise AccountChanged('私聊消息会话、标识、时间或序号不符合任务，已停止并保留断点') from None
        return result

    def _read_edge(self, state, start, end, ascending):
        messages, _ = self._request(state, start, end, ascending=ascending)
        return self._validate(messages, state, start, end)

    def _recover_oldest(self, state, start, end, saved):
        """Fill an older gap by walking forward in time until saved records connect."""
        target = min((stamp for _, stamp in saved.values()), default=end)
        cursor_start = start
        recovered = 0
        for _ in range(MAX_PAGES):
            messages, exhausted = self._request(state, cursor_start, target, ascending=True)
            found = self._validate(messages, state, cursor_start, target)
            if not found:
                raise NativeError('分段旧消息补全返回空页，将保留已取消息并重试')
            records = [record[3] for record in found]
            next_cursor = min((record[1] for record in found if record[1] > 0), default=0)
            inserted = self.store.save_page(state['id'], records, str(next_cursor))
            recovered += inserted
            latest = max(record[2] for record in found)
            connected = any(record[0] in saved for record in found)
            if (connected and latest >= target) or (not saved and latest >= target) or exhausted:
                return recovered
            if latest == cursor_start and not inserted:
                raise NativeError('分段旧消息补全游标未推进，将保留已取消息并重试')
            # Timestamps are inclusive. Repeating the boundary second is safe because
            # message IDs are deduplicated, and it avoids skipping same-second records.
            cursor_start = latest
        raise NativeError('分段旧消息补全达到安全上限，将保留已取消息并重试')

    def _verify_segment(self, state, start, end):
        saved = self.store.edge_records(state['id'], start, end)
        matched = 0
        for ascending in (True, False):
            records = self._read_edge(state, start, end, ascending)
            if not records and saved:
                raise NativeError('分段首尾回查发现缺失，将保留已取消息并重试')
            missing = [record for record in records if saved.get(record[0]) is None]
            if missing:
                if not ascending:
                    raise NativeError('分段首尾回查发现缺失，将保留已取消息并重试')
                self._recover_oldest(state, start, end, saved)
                saved = self.store.edge_records(state['id'], start, end)
            for ident, seq, stamp, _ in records:
                if saved.get(ident) != (seq, stamp):
                    raise NativeError('分段首尾回查发现缺失，将保留已取消息并重试')
            matched += bool(records)
        return matched

    def _fetch_segment(self, state, start, end):
        cursor = str(state['cursor'] or '0')
        empty = 0
        for _ in range(MAX_PAGES):
            # Filtered queries reliably find a segment's latest page, but this QQ
            # build ignores their cursor for C2C. Sequence queries paginate older
            # records inclusively and are bounded again in Python by time and peer.
            mode = 'seq' if cursor != '0' else None
            messages, exhausted = self._request(state, start, end, cursor, mode=mode)
            found = self._validate(messages, state, start, end, cursor, bounded=mode is None)
            if not found:
                if exhausted and cursor != '0':
                    break
                empty += 1
                if empty >= 2:
                    break
                self._wait(2)
                continue
            empty = 0
            records = [record for record in found if start <= record[2] <= end]
            # Some valid C2C records have msgSeq=0. Persist them by message ID,
            # but never let that placeholder move or stall the pagination cursor.
            next_cursor = min((record[1] for record in found if record[1] > 0), default=0)
            if records:
                self.store.save_page(state['id'], [record[3] for record in records], str(next_cursor))
            older = any(record[2] < start for record in found)
            if older or exhausted or next_cursor <= 1:
                break
            if cursor != '0' and next_cursor >= int(cursor):
                # Inclusive cursors repeat their boundary. Stop here and let the
                # independent edge checks prove that no older record is missing.
                break
            cursor = str(next_cursor)
            state = self.store.get(state['id'])
            if self.cancel.is_set():
                raise InterruptedError()
        else:
            raise NativeError('私聊分页达到安全上限，已保存现有消息；可以继续读取')
        return self._verify_segment(self.store.get(state['id']), start, end)

    def _capture(self, ident):
        state = self.store.get(ident)
        self._check(state)
        for attempt in range(3):
            try:
                while True:
                    state = self.store.get(ident)
                    range_end = int(state['range_end'] or state['end'])
                    if range_end < state['start']:
                        return self._complete(ident)
                    segment_start = max(state['start'], range_end - SEGMENT_SECONDS + 1)
                    first = datetime.fromtimestamp(segment_start, TZ).date()
                    last = datetime.fromtimestamp(range_end, TZ).date()
                    self.store.update(ident, status='running', message=f'正在读取 {first} 至 {last} 的私聊')
                    self._fetch_segment(state, segment_start, range_end)
                    if segment_start <= state['start']:
                        return self._complete(ident)
                    self.store.update(ident, range_end=segment_start - 1, cursor='0', status='running')
            except NativeError as error:
                if attempt == 2:
                    raise
                self.store.update(ident, cursor='0', status='waiting',
                                  message=f'本段未完成，冷却后将重新核对：{error}', error='')
                self._wait(30 * (attempt + 1))
        raise NativeError('好友年度读取重试耗尽')

    def _complete(self, ident):
        state = self.store.get(ident)
        self._verify_segment(state, state['start'], state['end'])
        note = '已按周读取并复核全年首尾；QQ 未保留或无法返回的消息不在报告内。'
        message = f"已完成 {state['year']} 年私聊读取与边界复核，共 {state['messages']:,} 条，可以生成年度报告"
        self.store.update(ident, status='complete', message=message, note=note, error='',
                          cursor='0', range_end=state['start'] - 1)
        return self.store.get(ident)

    def _run(self, ident):
        try:
            self._capture(ident)
        except InterruptedError:
            self.store.update(ident, status='paused', message='已暂停，消息和读取位置均已保存')
        except (ConnectionError, AccountChanged, NativeError) as error:
            self.store.update(ident, status='paused', message=str(error), error=str(error))
        except Exception:
            from ..infra.log import get
            get('friends').exception('Friend history capture failed: %s', ident)
            self.store.update(ident, status='paused', message='读取未完成，已保存现有消息；请检查连接后继续',
                              error='unexpected_error')
        finally:
            with self.lock:
                if self.active == ident:
                    self.active = None
