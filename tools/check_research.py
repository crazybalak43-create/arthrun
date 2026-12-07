"""Verify integrated evidence and run only its offline audit/tests on disposable copies."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from verify_research_package import verify_archive

REPO = Path(__file__).resolve().parents[1]
ARCHIVE = REPO/'research/packages/token_guard_public_research_asset.zip'
ASSET = Path('research/TG-FRESH-P1-001')


def verify_integrated():
    receipt = verify_archive(ARCHIVE)
    with zipfile.ZipFile(ARCHIVE) as z:
        names = [n for n in z.namelist() if n.startswith(str(ASSET).replace('\\', '/')+'/') and not n.endswith('/')]
        actual = {p.relative_to(REPO).as_posix() for p in (REPO/ASSET).rglob('*')
                  if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}
        if actual != set(names): raise ValueError('integrated research inventory differs from public export')
        for name in names:
            if (REPO/name).read_bytes() != z.read(name):
                raise ValueError('integrated research bytes differ: '+name)
    return receipt


def main():
    receipt = verify_integrated()
    with tempfile.TemporaryDirectory(prefix='token-guard-offline-') as scratch:
        root = Path(scratch)
        target = root/ASSET
        shutil.copytree(REPO/ASSET, target, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        # This child guard applies before importing any research code. The live runner is never loaded.
        guard = "import socket; socket.socket.connect=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('network forbidden')); socket.socket.connect_ex=socket.socket.connect; "
        audit = subprocess.run([sys.executable, '-c', guard+
                               "import runpy; runpy.run_path('research/TG-FRESH-P1-001/audit.py', run_name='__main__')"],
                               cwd=root, capture_output=True, text=True)
        if audit.returncode:
            sys.stderr.write(audit.stderr); raise SystemExit(audit.returncode)
        tests = subprocess.run([sys.executable, '-c', guard+
                               "import unittest; unittest.main(module=None, argv=['unittest','discover','-s','research/TG-FRESH-P1-001','-p','test_audit.py','-v'])"],
                               cwd=root, capture_output=True, text=True)
        sys.stderr.write(tests.stderr)
        if tests.returncode: raise SystemExit(tests.returncode)
        if 'Ran 8 tests' not in tests.stderr or 'OK' not in tests.stderr:
            raise RuntimeError('expected eight research integrity tests')
        result = json.loads(audit.stdout)
        tasks = json.loads((target/'frozen/tasks.json').read_text(encoding='utf-8'))
        identities = [t['id'] for t in tasks]
        if len(identities) != len(set(identities)) or len(identities) != 4 or any(len(t['rounds']) != 2 for t in tasks):
            raise ValueError('unexpected trajectory/checkpoint manifest')
        receipt.update(audit_result=result, trajectory_identities=identities, trajectory_count=4,
                       checkpoints_per_arm=8, statistical_independence_established=False,
                       research_audit_executed=True, research_integrity_tests_executed=True,
                       research_integrity_tests_passed=8, integrated_source_unchanged=True,
                       integration_performed=True,
                       next_step='Offline research verification complete; publication requires owner approval.')
    verify_integrated()
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__': main()
