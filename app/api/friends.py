"""Local-only QQ friend list, private-history capture and annual report APIs."""
from __future__ import annotations

import json

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import Response

from .system import _require_local_origin
from ..friends.export import download_headers, render_html
from ..friends.history import READY
from ..friends.summary import SUMMARY_VERSION, build_summary
from ..napcat.client import ConnectionError
from ..napcat.runtime import atomic_json

router = APIRouter(prefix='/api/friends')


def local(request):
    _require_local_origin(request)
    return request.app.state.napcat


def manager(request):
    return request.app.state.friend_tasks


@router.get('/list')
def friends(request: Request, cached: bool = False):
    runtime = local(request)
    try:
        if cached:
            try:
                saved = json.loads((runtime.root / 'friends.json').read_text(encoding='utf-8'))
                account = (runtime.client.status().get('account') or {}).get('uin')
                return saved['friends'] if str(account) == str(saved['account']) else []
            except (OSError, ValueError, KeyError):
                return []
        login = runtime.client.status()['account']
        account = login['uin']
        if not account or str(account) == '0' or login.get('online') is False:
            raise ValueError('请先登录 QQ')
        result = runtime.client.query('friends', account)
        if isinstance(result, dict):
            result = result.get('data') or result.get('friends') or []
        if not isinstance(result, list):
            raise ValueError('好友列表返回格式无效')
        rows = []
        for friend in result:
            if not isinstance(friend, dict):
                continue
            core = friend.get('coreInfo') if isinstance(friend.get('coreInfo'), dict) else friend
            uin = str(core.get('id') or core.get('uin') or core.get('user_id') or '')
            uid = str(core.get('uid') or '')
            if not uin.isascii() or not uin.isdigit() or not uid:
                continue
            nickname = str(core.get('nickname') or core.get('nick') or '')
            remark = str(core.get('remark') or '')
            rows.append({'id': uin, 'uid': uid, 'nickname': nickname, 'remark': remark,
                         'name': remark or nickname or uin})
        rows.sort(key=lambda row: row['name'].casefold())
        atomic_json(runtime.root / 'friends.json', {'account': str(account), 'friends': rows})
        return rows
    except (ValueError, ConnectionError, KeyError) as error:
        message = str(error) if isinstance(error, ValueError) and str(error) == '请先登录 QQ' else '好友列表暂不可用，请确认 QQ 已登录后重试'
        raise HTTPException(503, message) from None


@router.get('/tasks')
def tasks(request: Request):
    local(request)
    return manager(request).store.list()


@router.post('/tasks')
def create_task(request: Request, body: dict = Body(...)):
    runtime = local(request)
    try:
        login = runtime.client.status()['account']
        if not login.get('uin') or str(login['uin']) == '0' or login.get('online') is False:
            raise ValueError('请先在 QQ 窗口登录或完成验证')
        state = manager(request).store.create(
            account=login['uin'], friend_uid=body.get('uid', ''), friend_uin=body.get('id', ''),
            friend_name=body.get('name', ''), self_name=login.get('nick') or '我', year=body.get('year'))
        return manager(request).start(state['id'])
    except (ValueError, KeyError) as error:
        raise HTTPException(400, str(error) if isinstance(error, ValueError) else '请先登录 QQ') from None
    except ConnectionError as error:
        raise HTTPException(503, str(error)) from None


@router.get('/tasks/{ident}')
def task(request: Request, ident: str):
    local(request)
    try:
        return manager(request).store.get(ident)
    except ValueError as error:
        raise HTTPException(404, str(error)) from None


@router.post('/tasks/{ident}/resume')
def resume(request: Request, ident: str):
    local(request)
    try:
        return manager(request).start(ident)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None


@router.post('/tasks/{ident}/refresh')
def refresh(request: Request, ident: str):
    local(request)
    try:
        manager(request).store.restart(ident)
        return manager(request).start(ident)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None


@router.post('/tasks/{ident}/pause')
def pause(request: Request, ident: str):
    local(request)
    try:
        return manager(request).pause(ident)
    except ValueError as error:
        raise HTTPException(404, str(error)) from None


def _summary(request, ident):
    state = task(request, ident)
    if state['status'] not in READY:
        raise HTTPException(409, '请先完成好友私聊读取，再生成年度报告')
    try:
        saved = manager(request).store.summary(ident)
        if saved.get('summaryVersion') == SUMMARY_VERSION:
            return saved
    except ValueError:
        pass
    raws = manager(request).store.raw_messages(ident)
    summary = build_summary(raws, state)
    manager(request).store.save_summary(ident, summary)
    return summary


@router.get('/tasks/{ident}/summary')
def get_summary(request: Request, ident: str):
    return _summary(request, ident)


@router.post('/tasks/{ident}/summary')
def generate_summary(request: Request, ident: str):
    state = task(request, ident)
    if state['status'] not in READY:
        raise HTTPException(409, '请先完成好友私聊读取，再生成年度报告')
    raws = manager(request).store.raw_messages(ident)
    summary = build_summary(raws, state)
    manager(request).store.save_summary(ident, summary)
    return summary


@router.get('/tasks/{ident}/summary/preview')
def preview_summary(request: Request, ident: str):
    summary = _summary(request, ident)
    html = render_html(summary, include_quotes=True)
    return Response(html, media_type='text/html; charset=utf-8')


@router.get('/tasks/{ident}/summary/export')
def export_summary(request: Request, ident: str, quotes: bool = False):
    summary = _summary(request, ident)
    html = render_html(summary, include_quotes=quotes)
    return Response(html, media_type='text/html; charset=utf-8', headers=download_headers(summary))
