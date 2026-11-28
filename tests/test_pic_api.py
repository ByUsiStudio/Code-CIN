"""`codecin.pic_api` 的单元与半集成用例。

`pic_api.py` 是 `pic login` / `pic whoami` 的底座（Cdifit 认证 + token 落盘），
此前只有 26% 覆盖率：`test_v620_pic_registry.py` 的两条端到端用例顺带碰到
`login()` 与 `whoami()`，其余分支（时间解析、token 过期刷新、401 重试、
AuthStore 的边界情况、服务端错误码归一）都没被验证过。

需要真实 HTTP 的部分复用 `test_v620_pic_registry` 里的假 Cdifit；纯逻辑与
错误分支用 monkeypatch 直接替换 `urlopen`，不依赖网络。
"""

import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from codecin import pic_api
from tests.test_v620_pic_registry import FakeCdifit

# ---------------------------------------------------------------- AuthState


def test_auth_state_identity_fields():
    state = pic_api.AuthState(user={'email': 'a@b.c', 'nickname': 'Neo'})
    assert state.email == 'a@b.c'
    assert state.display_name == 'Neo'

    # 没有 nickname 退回 name, 再退回 email, 最后退回 id, 都没有则 unknown
    assert pic_api.AuthState(user={'name': 'The One'}).display_name == 'The One'
    assert pic_api.AuthState(user={'email': 'a@b.c'}).display_name == 'a@b.c'
    assert pic_api.AuthState(user={'id': 'u9'}).display_name == 'u9'
    assert pic_api.AuthState().display_name == 'unknown'
    assert pic_api.AuthState().email == ''


def test_auth_state_roundtrip_and_defaults():
    state = pic_api.AuthState(
        api_base='https://api.example', access_token='at', refresh_token='rt',
        access_expires='2030-01-01T00:00:00Z',
        refresh_expires='2030-02-01T00:00:00Z', user={'email': 'x@y.z'})
    payload = state.to_dict()
    assert payload['access_token'] == 'at' and payload['user'] == {'email': 'x@y.z'}

    restored = pic_api.AuthState.from_dict(payload)
    assert restored == state

    # 缺字段 / None 都退回安全默认值, 不能抛
    empty = pic_api.AuthState.from_dict({})
    assert empty.api_base == pic_api.DEFAULT_API_BASE
    assert empty.access_token == '' and empty.user == {}
    assert pic_api.AuthState.from_dict({'user': None}).user == {}


# ---------------------------------------------------------------- 时间工具


@pytest.mark.parametrize('value', [
    '2026-01-02T03:04:05Z',
    '2026-01-02T03:04:05+00:00',
    '2026-01-02T11:04:05+08:00',
    '2026-01-02T03:04:05',
])
def test_parse_time_accepts_iso_forms(value):
    parsed = pic_api._parse_time(value)
    assert isinstance(parsed, datetime)
    assert parsed.tzinfo is not None           # 一律补成带时区


@pytest.mark.parametrize('value', [None, '', '   ', 'not-a-date', 0, '2026-13-40'])
def test_parse_time_returns_none_on_garbage(value):
    assert pic_api._parse_time(value) is None


def test_expiring_boundaries():
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    soon = (datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat()

    assert pic_api._expiring(past) is True
    assert pic_api._expiring(future) is False
    # skew 的语义: 剩 10 秒也算「快过期」(默认 skew=60)
    assert pic_api._expiring(soon) is True
    assert pic_api._expiring(soon, skew=0) is False
    # 解析不出来时按「不过期」处理 (宁可让服务端拒绝, 也不要无谓刷新)
    assert pic_api._expiring(None) is False
    assert pic_api._expiring('garbage') is False


def test_pic_home_and_auth_path_follow_env(tmp_path, monkeypatch):
    monkeypatch.setenv('PIC_HOME', str(tmp_path))
    assert pic_api._pic_home() == os.path.abspath(str(tmp_path))
    assert pic_api.auth_path() == os.path.join(os.path.abspath(str(tmp_path)),
                                               'auth.json')


# ---------------------------------------------------------------- AuthStore


def test_auth_store_roundtrip(tmp_path):
    store = pic_api.AuthStore(path=str(tmp_path / 'nested' / 'auth.json'))
    assert store.load() is None                       # 文件不存在

    state = pic_api.AuthState(access_token='at', refresh_token='rt',
                              user={'email': 'a@b.c'})
    store.save(state)                                 # 会自动建父目录
    assert os.path.isfile(store.path)

    loaded = store.load()
    assert loaded is not None and loaded.access_token == 'at'
    assert loaded.user == {'email': 'a@b.c'}

    with open(store.path, encoding='utf-8') as f:
        assert json.load(f)['access_token'] == 'at'

    store.clear()
    assert store.load() is None
    store.clear()                                     # 幂等


@pytest.mark.parametrize('content', [
    'not json',                                       # 坏 JSON
    '[]',                                             # 不是对象
    '{"access_token": ""}',                           # 没 token = 未登录
])
def test_auth_store_load_rejects_bad_content(tmp_path, content):
    path = tmp_path / 'auth.json'
    path.write_text(content, encoding='utf-8')
    assert pic_api.AuthStore(path=str(path)).load() is None


# ---------------------------------------------------------------- 客户端


def test_client_url_join():
    client = pic_api.CdifitClient(api_base='https://api.example/')
    assert client.api_base == 'https://api.example'
    assert client._url('/x') == 'https://api.example/x'
    assert client._url('x') == 'https://api.example/x'
    # 绝对地址原样返回 (重定向/分页链接)
    assert client._url('https://other/y') == 'https://other/y'


def test_token_and_ensure_token_without_auth():
    client = pic_api.CdifitClient()
    assert client._token() is None
    with pytest.raises(pic_api.ApiError) as exc:
        client.ensure_token()
    assert exc.value.status == 401
    assert 'pic login' in str(exc.value)

    client.auth = pic_api.AuthState(access_token='at')
    assert client._token() == 'at'
    client.ensure_token()                             # 有 token 且无过期时间 -> 不刷新


def test_refresh_if_needed_skips_when_not_expired(monkeypatch):
    calls = []
    client = pic_api.CdifitClient(auth=pic_api.AuthState(access_token='at'))
    monkeypatch.setattr(client, 'refresh', lambda: calls.append('refresh'))
    client._refresh_if_needed()
    assert calls == []

    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    client.auth.access_expires = future
    client._refresh_if_needed()
    assert calls == []

    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    client.auth.access_expires = past
    client._refresh_if_needed()
    assert calls == ['refresh']


def test_send_wraps_connection_error():
    client = pic_api.CdifitClient(api_base='http://127.0.0.1:1', timeout=2)
    with pytest.raises(pic_api.ApiError) as exc:
        client._send('GET', '/x')
    assert '无法连接 Cdifit API' in str(exc.value)


class _Resp:
    def __init__(self, payload: bytes, status: int = 200):
        self._payload = payload
        self.status = status

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _patch_urlopen(monkeypatch, payload: bytes, status: int = 200):
    monkeypatch.setattr(pic_api.urllib.request, 'urlopen',
                        lambda *a, **k: _Resp(payload, status))


def test_send_rejects_non_json(monkeypatch):
    _patch_urlopen(monkeypatch, b'<html>oops</html>', status=502)
    client = pic_api.CdifitClient(api_base='https://api.example')
    with pytest.raises(pic_api.ApiError) as exc:
        client._send('GET', '/x')
    assert exc.value.status == 502
    assert '非 JSON' in str(exc.value)


def test_send_maps_two_factor_code(monkeypatch):
    _patch_urlopen(monkeypatch, json.dumps({'code': 203, 'data': 'sess-1'}).encode())
    client = pic_api.CdifitClient(api_base='https://api.example')
    with pytest.raises(pic_api.TwoFactorRequired) as exc:
        client._send('POST', '/session/token', {'email': 'a'})
    assert exc.value.session == 'sess-1'


def test_send_normalizes_auth_error_to_status(monkeypatch):
    """Cdifit 对无效 token 返回 HTTP 200 + code=401, 必须归一成 status=401。"""
    _patch_urlopen(monkeypatch, json.dumps({'code': 401, 'msg': 'token expired'}).encode())
    client = pic_api.CdifitClient(api_base='https://api.example')
    with pytest.raises(pic_api.ApiError) as exc:
        client._send('GET', '/me', token='bad')
    assert exc.value.status == 401
    assert 'token expired' in str(exc.value)


def test_request_retries_with_refresh_on_401(monkeypatch):
    client = pic_api.CdifitClient(
        api_base='https://api.example',
        auth=pic_api.AuthState(access_token='old', refresh_token='rt'))
    sent = []

    def fake_send(method, path, body=None, token=None):
        sent.append(token)
        if token == 'old':
            raise pic_api.ApiError('expired', status=401)
        return {'ok': True}

    def fake_refresh():
        client.auth.access_token = 'new'

    monkeypatch.setattr(client, '_send', fake_send)
    monkeypatch.setattr(client, 'refresh', fake_refresh)

    assert client._request('GET', '/me') == {'ok': True}
    assert sent == ['old', 'new']       # 先失败, 刷新后重试成功


def test_request_does_not_retry_when_no_refresh_token(monkeypatch):
    client = pic_api.CdifitClient(api_base='https://api.example',
                                  auth=pic_api.AuthState(access_token='old'))

    def fake_send(*a, **k):
        raise pic_api.ApiError('expired', status=401)

    monkeypatch.setattr(client, '_send', fake_send)
    with pytest.raises(pic_api.ApiError):
        client._request('GET', '/me')


def test_request_requires_login():
    client = pic_api.CdifitClient(api_base='https://api.example')
    with pytest.raises(pic_api.ApiError) as exc:
        client._request('GET', '/me')
    assert exc.value.status == 401


# ---------------------------------------------------------------- 登录 (真 HTTP)


def test_login_against_fake_cdifit(tmp_path, monkeypatch):
    auth = FakeCdifit().start()
    try:
        store = pic_api.AuthStore(path=str(tmp_path / 'auth.json'))
        client = pic_api.CdifitClient(api_base=auth.base, store=store)
        state = client.login(FakeCdifit.user['email'], 'secret')
        assert state.access_token == FakeCdifit.access
        assert state.user['email'] == FakeCdifit.user['email']
        # 登录成功后 token 必须落盘, 下次 `pic whoami` 才有得读
        assert store.load() is not None
        assert store.load().access_token == FakeCdifit.access
    finally:
        auth.stop()


def test_login_failure_raises_with_message(tmp_path):
    auth = FakeCdifit().start()
    try:
        client = pic_api.CdifitClient(
            api_base=auth.base,
            store=pic_api.AuthStore(path=str(tmp_path / 'auth.json')))
        with pytest.raises(pic_api.ApiError) as exc:
            client.login(FakeCdifit.user['email'], 'wrong-password')
        # 假服务端按 Cdifit 的真实习惯回 HTTP 200 + code=40001:
        # 业务错误码留在 `code` 里, status 仍是 HTTP 状态 (200)。
        assert 'invalid credentials' in str(exc.value)
        assert exc.value.code == 40001
        # 失败时不能把 token 落盘
        assert not os.path.exists(str(tmp_path / 'auth.json'))
    finally:
        auth.stop()


def test_login_without_access_token_in_response(monkeypatch):
    _patch_urlopen(monkeypatch, json.dumps({'code': 0, 'data': {
        'token': {}, 'user': {}}}).encode())
    client = pic_api.CdifitClient(api_base='https://api.example')
    with pytest.raises(pic_api.ApiError) as exc:
        client.login('a@b.c', 'x')
    assert '缺少 access_token' in str(exc.value)
