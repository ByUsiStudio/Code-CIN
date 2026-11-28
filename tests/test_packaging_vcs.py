"""`codecin.packaging.vcs` 的单元与集成测试。

分两类:

* **纯函数**（spec 解析 / 本地仓库识别）不依赖 `git` 命令, 任何机器都跑;
* **真仓库操作**（init / commit / tag / clone）需要 `git`, 缺命令时整体 skip。

真仓库用例一律建在 pytest 的 `tmp_path`（系统临时目录）里, **不建在仓库的
`.pytest_tmp` 下** —— 那些目录位于本仓库自己的工作区内, `git add -A` 会把整个
仓库暂存并提交进去 (`vcs.commit_all` 就是在跑 `git add -A`)。

这两个模块此前是覆盖率最低的一档（vcs.py 21%）: pic 的发布与安装全走它们,
却只被 pic 的端到端用例顺带覆盖到几条路径。
"""

import os
import subprocess

import pytest

from codecin.packaging import vcs
from tests.helpers import requires_git

# ---------------------------------------------------------------- 纯函数


@pytest.mark.parametrize('spec, expected', [
    ('https://github.com/u/r', True),
    ('http://example.com/r.git', True),
    ('git+ssh://git@host/u/r.git', True),
    ('git@github.com:u/r.git', True),
    ('ssh://git@host/u/r', True),
    ('git://host/r', True),
    ('file:///C:/repos/r', True),
    # 只要带 git 能识别的协议前缀就算 git 地址, 不猜后缀 (.zip 交给 git 自己报错)
    ('https://example.com/r.zip', True),
    ('hello', False),
    ('hello/util', False),
    ('', False),
    ('   ', False),
])
def test_is_git_spec(spec, expected):
    assert vcs.is_git_spec(spec) is expected


@pytest.mark.parametrize('spec, url, ref', [
    ('https://h/u/r.git', 'https://h/u/r.git', None),
    ('https://h/u/r.git@v1.2.0', 'https://h/u/r.git', 'v1.2.0'),
    ('https://h/u/r.git@abc1234', 'https://h/u/r.git', 'abc1234'),
    # git+ 前缀只是让人看清是 git 地址, 解析时要剥掉
    ('git+https://h/u/r.git', 'https://h/u/r.git', None),
    # scp 风格: 最后一个 @ 之后不含 / 或 : 才算 ref
    ('git@github.com:u/r.git', 'git@github.com:u/r.git', None),
    ('git@github.com:u/r.git@v2', 'git@github.com:u/r.git', 'v2'),
    # 尾部带路径时不是 ref (避免把 https://h/u@v/r 拆坏)
    ('https://h/u@v/r', 'https://h/u@v/r', None),
])
def test_split_git_spec(spec, url, ref):
    assert vcs.split_git_spec(spec) == (url, ref)


def test_split_git_spec_keeps_unparseable_input():
    """空字符串不抛异常, 原样返回 (调用方靠 is_git_spec 先过滤)。"""
    assert vcs.split_git_spec('') == ('', None)


def test_local_repo_path_recognizes_plain_and_file_url(tmp_path):
    repo = tmp_path / 'repo'
    (repo / '.git').mkdir(parents=True)
    plain = str(repo)
    assert vcs._local_repo_path(plain) == os.path.abspath(plain)
    file_url = 'file://' + plain.replace(os.sep, '/')
    assert vcs._local_repo_path(file_url) == os.path.abspath(plain)


def test_local_repo_path_normalizes_drive_letter_file_url(tmp_path):
    """`file:///C:/...` 这种带三个斜杠的写法也要能归一化。"""
    repo = tmp_path / 'repo2'
    (repo / '.git').mkdir(parents=True)
    text = repo.as_posix()                 # E:/a/b
    assert vcs._local_repo_path('file:///' + text) == os.path.abspath(str(repo))


def test_local_repo_path_rejects_non_repo_and_missing(tmp_path):
    plain = tmp_path / 'plain'
    plain.mkdir()
    assert vcs._local_repo_path(str(plain)) is None
    assert vcs._local_repo_path(str(tmp_path / 'nope')) is None
    assert vcs._local_repo_path('https://example.com/r.git') is None


@pytest.mark.parametrize('spec, expected', [
    ('', False),
    ('  ', False),
])
def test_is_git_spec_blank(spec, expected):
    assert vcs.is_git_spec(spec) is expected


# ---------------------------------------------------------------- 真仓库


def _git_env(monkeypatch):
    monkeypatch.setenv('GIT_AUTHOR_NAME', 'Test')
    monkeypatch.setenv('GIT_AUTHOR_EMAIL', 'test@example.com')
    monkeypatch.setenv('GIT_COMMITTER_NAME', 'Test')
    monkeypatch.setenv('GIT_COMMITTER_EMAIL', 'test@example.com')


def _init_repo(base, monkeypatch, name='repo'):
    """在临时目录里**强制**新建一个仓库（不受外层仓库影响）。"""
    _git_env(monkeypatch)
    path = os.path.join(str(base), name)
    os.makedirs(path, exist_ok=True)
    subprocess.run(['git', 'init', '--quiet'], cwd=path, check=True,
                   capture_output=True)
    with open(os.path.join(path, 'a.txt'), 'w', encoding='utf-8') as f:
        f.write('a\n')
    return path


@requires_git
def test_git_available_reports_true():
    assert vcs.git_available() is True


@requires_git
def test_is_repo_detects_git_dir_and_subdir(tmp_path, monkeypatch):
    repo = _init_repo(tmp_path, monkeypatch)
    assert vcs.is_repo(repo) is True
    sub = os.path.join(repo, 'pkg')
    os.makedirs(sub)
    # monorepo 子目录: 没有自己的 .git, 但 `rev-parse` 认它
    assert vcs.is_repo(sub) is True
    outside = os.path.join(str(tmp_path), 'outside')
    os.makedirs(outside)
    assert vcs.is_repo(outside) is False


@requires_git
def test_commit_tag_and_rev_roundtrip(tmp_path, monkeypatch):
    repo = _init_repo(tmp_path, monkeypatch)
    assert vcs.is_clean(repo) is False           # 有未跟踪文件
    vcs.commit_all(repo, 'first')
    assert vcs.is_clean(repo) is True
    rev = vcs.current_rev(repo)
    assert len(rev) == 40 and all(c in '0123456789abcdef' for c in rev)

    assert vcs.create_tag(repo, 'v0.1.0', 'first release') is True
    # 同名标签第二次创建是幂等的, 返回 False 而不是抛错
    assert vcs.create_tag(repo, 'v0.1.0') is False
    assert 'v0.1.0' in vcs.list_tags(repo)

    with pytest.raises(vcs.VcsError):
        vcs.list_tags()                          # path/url 都为 None


@requires_git
def test_remote_url_returns_none_without_remote(tmp_path, monkeypatch):
    repo = _init_repo(tmp_path, monkeypatch)
    assert vcs.remote_url(repo) is None
    subprocess.run(['git', 'remote', 'add', 'origin',
                    'https://example.com/r.git'], cwd=repo, check=True,
                   capture_output=True)
    assert vcs.remote_url(repo) == 'https://example.com/r.git'
    assert vcs.remote_url(repo, 'upstream') is None


@requires_git
def test_clone_local_repo_and_checkout_ref(tmp_path, monkeypatch):
    repo = _init_repo(tmp_path, monkeypatch, 'src')
    vcs.commit_all(repo, 'first')
    vcs.create_tag(repo, 'v1')
    with open(os.path.join(repo, 'b.txt'), 'w', encoding='utf-8') as f:
        f.write('b\n')
    vcs.commit_all(repo, 'second')

    dest = os.path.join(str(tmp_path), 'cloned')
    vcs.clone(repo, dest)
    assert os.path.isfile(os.path.join(dest, 'a.txt'))
    assert os.path.isfile(os.path.join(dest, 'b.txt'))

    dest_tag = os.path.join(str(tmp_path), 'cloned-tag')
    vcs.clone(repo, dest_tag, ref='v1')
    assert os.path.isfile(os.path.join(dest_tag, 'a.txt'))
    # 克隆到标签: 第二次提交的文件不应存在
    assert not os.path.exists(os.path.join(dest_tag, 'b.txt'))


@requires_git
def test_clone_splits_inline_ref(tmp_path, monkeypatch):
    repo = _init_repo(tmp_path, monkeypatch, 'src2')
    vcs.commit_all(repo, 'first')
    vcs.create_tag(repo, 'v2')
    dest = os.path.join(str(tmp_path), 'cloned2')
    vcs.clone(f'{repo}@v2', dest)
    assert os.path.isfile(os.path.join(dest, 'a.txt'))


@requires_git
def test_run_reports_git_failure_as_vcs_error(tmp_path):
    outside = os.path.join(str(tmp_path), 'not-a-repo')
    os.makedirs(outside)
    with pytest.raises(vcs.VcsError) as exc:
        vcs.current_rev(outside)
    assert 'git rev-parse HEAD 失败' in str(exc.value)


@requires_git
def test_clone_unknown_remote_raises_vcs_error(tmp_path):
    with pytest.raises(vcs.VcsError):
        vcs.clone(os.path.join(str(tmp_path), 'does-not-exist'),
                  os.path.join(str(tmp_path), 'dest'))
