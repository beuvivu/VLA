import os
import subprocess
import sys
import importlib.util
from pathlib import Path

import pytest

SCRIPT=Path(__file__).resolve().parents[1]/'scripts'/'persist_site.py'


def git(cwd,*args):
    return subprocess.run(['git',*args],cwd=cwd,check=True,text=True,capture_output=True).stdout.strip()


def remote_fixture(tmp_path):
    remote=tmp_path/'origin.git';git(tmp_path,'init','--bare','--initial-branch=main',str(remote))
    first=tmp_path/'first';git(tmp_path,'clone',str(remote),str(first))
    for key,value in [('user.name','Test'),('user.email','test@example.test')]:git(first,'config',key,value)
    (first/'README').write_text('seed');git(first,'add','.');git(first,'commit','-m','seed');git(first,'push','origin','main')
    queued=tmp_path/'queued';git(tmp_path,'clone',str(remote),str(queued))
    path=first/'data'/'forecast'/'ledger.jsonl';path.parent.mkdir(parents=True);path.write_text('new committed forecast\n')
    git(first,'add','.');git(first,'commit','-m','predecessor update');git(first,'push','origin','main')
    return remote,first,queued


@pytest.mark.parametrize('mode',['sync','persist'])
def test_queued_checkout_with_no_changes_gets_latest_ledger(tmp_path,mode):
    _,first,queued=remote_fixture(tmp_path)
    result=subprocess.run([sys.executable,str(SCRIPT),mode],cwd=queued,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert (queued/'data'/'forecast'/'ledger.jsonl').read_text()=='new committed forecast\n'
    assert git(queued,'rev-parse','HEAD')==git(first,'rev-parse','HEAD')


def test_rejected_push_never_satisfies_publication_barrier(tmp_path):
    remote,_,queued=remote_fixture(tmp_path)
    git(queued,'pull','--rebase')
    journal=queued/'data'/'results'/'results.jsonl';journal.parent.mkdir(parents=True);journal.write_text('new local result\n')
    hook=remote/'hooks'/'pre-receive';hook.write_text('#!/bin/sh\nexit 1\n');hook.chmod(0o755)
    result=subprocess.run([sys.executable,str(SCRIPT),'persist'],cwd=queued,capture_output=True,text=True)
    assert result.returncode!=0
    assert git(queued,'rev-parse','HEAD')!=git(queued,'rev-parse','origin/main')
    assert journal.read_text()=='new local result\n'


def test_remote_advance_after_accepted_push_retries_publication(tmp_path, monkeypatch):
    _, first, queued = remote_fixture(tmp_path)
    git(queued, 'pull', '--rebase')
    journal = queued / 'data/results/results.jsonl'
    journal.parent.mkdir(parents=True)
    journal.write_text('new local result\n')
    spec = importlib.util.spec_from_file_location('persist_site', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    actual_git = module.git
    advanced = False

    def advancing_git(*args):
        nonlocal advanced
        result = actual_git(*args)
        if args[0] == 'push' and not advanced:
            advanced = True
            git(first, 'pull', '--ff-only', 'origin', 'main')
            (first / 'README').write_text('concurrent update')
            git(first, 'add', 'README')
            git(first, 'commit', '-m', 'concurrent update after publication')
            git(first, 'push', 'origin', 'main')
        return result

    monkeypatch.chdir(queued)
    monkeypatch.setattr(module, 'git', advancing_git)
    module.persist()

    assert advanced
    assert git(queued, 'rev-parse', 'HEAD') == git(first, 'rev-parse', 'HEAD')
    assert (queued / 'README').read_text() == 'concurrent update'
    assert journal.read_text() == 'new local result\n'


def test_the_workflow_requires_persistence_before_cache_and_page_publication(workflow_files):
    yaml=pytest.importorskip('yaml')
    steps=yaml.safe_load(workflow_files['results.yml'].read_text(encoding='utf-8'))['jobs']['results']['steps']
    barrier=next(i for i,s in enumerate(steps) if s.get('id')=='persist')
    assert 'persist_site.py persist' in steps[barrier]['run']
    save,=[i for i,s in enumerate(steps) if 'actions/cache/save' in s.get('uses','')]
    call,=[i for i,s in enumerate(steps) if '/dispatches' in s.get('run','')]
    assert barrier<save<call
    assert "steps.persist.outcome == 'success'" in steps[save]['if']
    assert "steps.persist.outputs.committed == 'true'" in steps[call]['if']


@pytest.mark.parametrize('mode,changed,rejected,want',[
    ('persist',True,False,'committed=true\n'),('persist',False,False,'committed=false\n'),
    ('persist',True,True,''),('sync',True,False,''),
])
def test_only_a_published_commit_is_reported_to_the_workflow(tmp_path,mode,changed,rejected,want):
    remote,_,queued=remote_fixture(tmp_path)
    if changed:
        journal=queued/'data'/'results'/'results.jsonl';journal.parent.mkdir(parents=True);journal.write_text('new local result\n')
    if rejected:
        hook=remote/'hooks'/'pre-receive';hook.write_text('#!/bin/sh\nexit 1\n');hook.chmod(0o755)
    output=tmp_path/'output';output.write_text('')
    result=subprocess.run([sys.executable,str(SCRIPT),mode],cwd=queued,capture_output=True,text=True,
                          env={**os.environ,'GITHUB_OUTPUT':str(output)})
    assert (result.returncode!=0) is rejected,result.stderr
    assert output.read_text()==want
    assert (git(queued,'ls-tree','--name-only','-r','origin/main').count('results.jsonl')==1) is (want=='committed=true\n')
