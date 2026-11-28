"""`codecin.pic_registry.RegistryClient` 的客户端级用例。

已有的 `test_v620_pic_registry.py` 走的是 `pic` 命令的端到端路径（登录 → 发布 →
安装），只覆盖到客户端的一小部分方法；`pic_registry.py` 因此长期停在 22% 覆盖率。
这里直接对着假服务端调用客户端，把每个 API 方法与错误分支都过一遍。

假服务端 (`FakeRegistry` / `FakeCdifit`) 从那个模块复用，避免再维护一份 200 行的
HTTP 桩；只有 10 行的 `fake_services` 夹具在本文件里重新声明了一次。
"""

import hashlib
import os

import pytest

from codecin import pic_registry as reg
from codecin.packaging.model import load_package_manifest
from tests.test_v620_pic_registry import FakeCdifit, FakeRegistry


@pytest.fixture()
def fake_services():
    """假 Cdifit + 假注册表 (实现复用 ``test_v620_pic_registry`` 的桩)。

    只把这 10 行夹具搬过来, 而不是 import 那个模块的夹具 —— 直接 import 会让
    「测试函数参数名」与「模块级 import 名」同名, ruff F811 会判成重复定义。
    """
    auth = FakeCdifit().start()
    registry = FakeRegistry().start()
    try:
        yield auth, registry
    finally:
        auth.stop()
        registry.stop()


TOKEN = FakeCdifit.access
REPO = 'https://example.com/cin-greet.git'
REV = 'a' * 40
ARCHIVE_BYTES = b'PK\x03\x04fake-cinpkg-payload'


def _package(root, name='greet', version='1.2.3', description='示例包'):
    """在 ``root`` 下造一个最小可发布的包 (pic.toml + src/<name>.cin)。"""
    pkg = os.path.join(str(root), name)
    os.makedirs(os.path.join(pkg, 'src'), exist_ok=True)
    with open(os.path.join(pkg, 'pic.toml'), 'w', encoding='utf-8') as f:
        f.write(f'[package]\n'
                f'name = "{name}"\n'
                f'version = "{version}"\n'
                f'description = "{description}"\n'
                f'license = "MIT"\n'
                f'keywords = ["demo", "greet"]\n'
                f'entry = "src/{name}.cin"\n')
    with open(os.path.join(pkg, 'src', f'{name}.cin'), 'w',
              encoding='utf-8') as f:
        f.write(f'function {name}() -> int {{\n    return 1\n}}\n')
    return pkg


def _archive(root, name='greet', version='1.2.3'):
    path = os.path.join(str(root), f'{name}-{version}.cinpkg')
    with open(path, 'wb') as f:
        f.write(ARCHIVE_BYTES)
    return path


def _client(registry, token=TOKEN):
    return reg.RegistryClient(base_url=registry.base, token=token)


def _publish(client, pkg, root, version='1.2.3'):
    meta = load_package_manifest(pkg)
    return client.publish(meta, repo=REPO, tag=f'v{version}', rev=REV,
                          archive_path=_archive(root, meta.name, version))


# ---------------------------------------------------------------- 无网络


def test_url_and_headers_composition():
    client = reg.RegistryClient(base_url='https://registry.example/', token='t0k')
    assert client.api == 'https://registry.example/api/v1'
    assert client._url('/packages') == 'https://registry.example/api/v1/packages'
    assert client._url('packages') == 'https://registry.example/api/v1/packages'

    plain = client._headers(False)
    assert plain['Accept'] == 'application/json'
    assert 'Authorization' not in plain
    authed = client._headers(True, 'application/json')
    assert authed['Authorization'] == 'Bearer t0k'
    assert authed['Content-Type'] == 'application/json'

    # 没有 token 时即使要求鉴权也不加 Authorization 头 (服务端会返回 401)
    anonymous = reg.RegistryClient(base_url='https://registry.example/')
    assert 'Authorization' not in anonymous._headers(True)


def test_default_base_url_is_central_registry():
    client = reg.RegistryClient()
    assert client.api == reg.DEFAULT_REGISTRY_URL.rstrip('/') + '/api/v1'


def test_connection_error_is_wrapped():
    """连不上服务器时抛 RegistryError, 而不是裸 URLError。"""
    client = reg.RegistryClient(base_url='http://127.0.0.1:1', timeout=2)
    with pytest.raises(reg.RegistryError) as exc:
        client.get_package('greet')
    assert '无法连接中央注册服务器' in str(exc.value)


# ---------------------------------------------------------------- 读


def test_get_package_and_version_after_publish(fake_services, tmp_path):
    _, registry = fake_services
    client = _client(registry)
    pkg = _package(tmp_path)
    published = _publish(client, pkg, tmp_path)

    record = client.get_package('greet')
    assert record is not None
    assert record['repo'] == REPO
    assert '1.2.3' in record['versions']

    entry = client.get_version('greet', '1.2.3')
    assert entry is not None
    assert entry['manifest_sha256'] == published['manifest_sha256']
    # 制品摘要在 PUT 阶段就是上传用的 archive_sha256
    assert entry['archive_sha256'] == hashlib.sha256(ARCHIVE_BYTES).hexdigest()


def test_missing_package_and_version_return_none(fake_services):
    _, registry = fake_services
    client = _client(registry)
    assert client.get_package('nope') is None
    assert client.get_version('nope', '1.0.0') is None


def test_list_and_search(fake_services, tmp_path):
    _, registry = fake_services
    client = _client(registry)
    _publish(client, _package(tmp_path), tmp_path)

    rows = client.list_packages()
    assert [row['name'] for row in rows] == ['greet']
    # 查询串过滤命中包名
    assert [r['name'] for r in client.list_packages('gre')] == ['greet']
    assert client.list_packages('zzz') == []

    result = client.search('gre')
    assert result['packages'] and result['total'] >= 1
    # 空目录也能拿到规范化的结构
    empty = client.search('nothing-matches-this')
    assert empty['packages'] == [] and empty['count'] == 0


def test_resolve_latest_and_constraint(fake_services, tmp_path):
    _, registry = fake_services
    client = _client(registry)
    _publish(client, _package(tmp_path), tmp_path)
    _publish(client, _package(tmp_path, 'greet', '2.0.0'), tmp_path)

    repo, version, entry = client.resolve('greet')
    assert repo == REPO
    assert version == '2.0.0'                    # latest 指针
    assert isinstance(entry, dict)

    _, version, _ = client.resolve('greet', '^1.0')
    assert version == '1.2.3'                    # 约束内取最高

    with pytest.raises(reg.RegistryError):
        client.resolve('greet', '^9')
    with pytest.raises(reg.RegistryError):
        client.resolve('missing-package')


# ---------------------------------------------------------------- 写


def test_download_artifact_roundtrip_and_checksum(fake_services, tmp_path):
    _, registry = fake_services
    client = _client(registry)
    _publish(client, _package(tmp_path), tmp_path)

    dest = os.path.join(str(tmp_path), 'out', 'greet.cinpkg')
    path, digest = client.download_artifact('greet', '1.2.3', dest)
    assert path == dest
    assert digest == hashlib.sha256(ARCHIVE_BYTES).hexdigest()
    with open(path, 'rb') as f:
        assert f.read() == ARCHIVE_BYTES

    # 期望摘要不符时拒绝并把半成品删掉
    bad = os.path.join(str(tmp_path), 'out', 'bad.cinpkg')
    with pytest.raises(reg.RegistryError) as exc:
        client.download_artifact('greet', '1.2.3', bad,
                                 expected_sha256='0' * 64)
    assert 'SHA-256 不匹配' in str(exc.value)
    assert not os.path.exists(bad)

    # 版本不存在时给出明确错误
    with pytest.raises(reg.RegistryError):
        client.download_artifact('greet', '9.9.9',
                                 os.path.join(str(tmp_path), 'x.cinpkg'))


def test_publish_requires_repo_and_archive(fake_services, tmp_path):
    _, registry = fake_services
    client = _client(registry)
    pkg = _package(tmp_path)
    meta = load_package_manifest(pkg)

    with pytest.raises(reg.RegistryError):
        client.publish(meta, repo='', tag='v1', rev=REV,
                       archive_path=_archive(tmp_path))
    with pytest.raises(reg.RegistryError):
        client.publish(meta, repo=REPO, tag='v1', rev=REV,
                       archive_path=os.path.join(str(tmp_path), 'nope.cinpkg'))


def test_publish_twice_same_source_is_idempotent(fake_services, tmp_path):
    _, registry = fake_services
    client = _client(registry)
    pkg = _package(tmp_path)
    first = _publish(client, pkg, tmp_path)
    second = _publish(client, pkg, tmp_path)
    assert first['archive_sha256'] == second['archive_sha256']
    assert second['artifact']['sha256'] == first['archive_sha256']


def test_unauthorized_publish_raises_401(fake_services, tmp_path):
    _, registry = fake_services
    anonymous = _client(registry, token=None)
    meta = load_package_manifest(_package(tmp_path))
    with pytest.raises(reg.RegistryError) as exc:
        anonymous.publish(meta, repo=REPO, tag='v1', rev=REV,
                          archive_path=_archive(tmp_path))
    assert exc.value.status == 401


def test_yank_hides_version_from_resolve(fake_services, tmp_path):
    _, registry = fake_services
    client = _client(registry)
    _publish(client, _package(tmp_path), tmp_path)

    assert client.resolve('greet')[1] == '1.2.3'
    assert client.yank('greet', '1.2.3')['yanked'] is True
    with pytest.raises(reg.RegistryError):
        client.resolve('greet')


# ---------------------------------------------------------------- 纯函数


def test_package_digests_are_stable_and_change_with_content(tmp_path):
    pkg = _package(tmp_path)
    meta = load_package_manifest(pkg)

    digest = reg.source_digest(pkg)
    assert digest == reg.source_digest(pkg)
    assert reg.manifest_digest(meta) == reg.manifest_digest(meta)

    files = list(reg.iter_package_files(pkg))
    assert files, 'iter_package_files 至少应返回 pic.toml'
    assert any(rel == 'pic.toml' for rel, _path in files)

    # 改一个源文件, 摘要必须变
    with open(os.path.join(pkg, 'src', 'greet.cin'), 'a',
              encoding='utf-8') as f:
        f.write('// touch\n')
    assert reg.source_digest(pkg) != digest


def test_package_modules_lists_cin_sources(tmp_path):
    pkg = _package(tmp_path)
    # 模块名是「去掉 .cin 与 src/ 前缀」的可导入名
    assert 'greet' in reg.package_modules(pkg)


@pytest.mark.parametrize('versions, expected', [
    (['1.0.0', '1.2.0', '2.0.0'], '2.0.0'),
    (['1.10.0', '1.9.0'], '1.10.0'),
    (['0.0.1'], '0.0.1'),
])
def test_version_helpers(versions, expected):
    assert reg._highest(versions) == expected
    assert reg._version_key(expected) == reg._version_key(expected)


def test_source_digest_rejects_missing_root(tmp_path):
    """源目录不存在必须报错, 不能算出「空树」的摘要 (否则不同包会串味)。"""
    with pytest.raises(reg.RegistryError) as exc:
        reg.source_digest(os.path.join(str(tmp_path), 'nope'))
    assert '源码目录不存在' in str(exc.value)
