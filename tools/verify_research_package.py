"""Verify a transferred public research ZIP offline; never execute or alter it."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

EXPECTED_SHA256 = '6d9b31a545915b97da5bd4b09435202843dbcd9b12bc80929de11aecd17eb5f0'
RESEARCH = 'research/TG-FRESH-P1-001/'
REQUIRED = {'INTEGRATION.md', 'SHA256SUMS', RESEARCH + 'audit.py', RESEARCH + 'test_audit.py',
            RESEARCH + 'PROVENANCE.md', RESEARCH + 'LICENSE', RESEARCH + 'frozen/freeze.json',
            RESEARCH + 'records/provider_responses.jsonl', RESEARCH + 'records/prices.json'}


def safe_name(name):
    if (not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_./-]+', name)
            or PurePosixPath(name).is_absolute() or PurePosixPath(name).as_posix() != name
            or any(p in {'..', '.', '.git', '.env', '__pycache__'} for p in name.split('/'))):
        raise ValueError('unsafe or noncanonical archive path')
    return name


def verify_archive(path, expected_sha256=EXPECTED_SHA256):
    """The default digest is pinned to the Cloud export; fixture tests supply their own digest."""
    path = Path(path)
    if path.stat().st_size > 10_000_000:
        raise ValueError('archive exceeds supported size')
    archive_bytes = path.read_bytes()
    digest = hashlib.sha256(archive_bytes).hexdigest()
    if digest != expected_sha256:
        raise ValueError('public package SHA256 mismatch')
    import io
    contents = {}
    folded = set()
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        entries = archive.infolist()
        if len(entries) > 256 or sum(i.file_size for i in entries) > 20_000_000:
            raise ValueError('archive expansion exceeds supported size')
        for entry in entries:
            if entry.orig_filename != entry.filename:
                raise ValueError('unsafe archive name normalized by ZIP reader')
            name = safe_name(entry.filename.rstrip('/') if entry.is_dir() else entry.filename)
            if name.casefold() in folded:
                raise ValueError('duplicate or case-colliding archive path')
            folded.add(name.casefold())
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if mode not in {0, stat.S_IFREG, stat.S_IFDIR} or entry.flag_bits & 1:
                raise ValueError('links, special files and encrypted entries are forbidden')
            if not entry.is_dir():
                contents[name] = archive.read(entry)
    if not REQUIRED <= contents.keys():
        raise ValueError('required public package files missing')
    manifest = {}
    for line in contents['SHA256SUMS'].decode('utf-8').splitlines():
        parts = line.split('  ', 1)
        if len(parts) != 2 or not re.fullmatch(r'[0-9a-f]{64}', parts[0]):
            raise ValueError('malformed SHA256SUMS')
        checksum, name = parts
        safe_name(name)
        if name in manifest:
            raise ValueError('duplicate manifest path')
        manifest[name] = checksum
    if set(manifest) != set(contents) - {'SHA256SUMS'}:
        raise ValueError('manifest must cover every distributed file except itself')
    for name, checksum in manifest.items():
        if hashlib.sha256(contents[name]).hexdigest() != checksum:
            raise ValueError('distributed file SHA256 mismatch')
    return dict(archive_sha256=digest, files=len(contents), manifest_verified=True,
                research_audit_executed=False, research_integrity_tests_executed=False,
                integration_performed=False, paid_calls=0,
                next_step='Inspect INTEGRATION.md and audit source; run offline audit/tests on a disposable copy; preserve original bytes.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive')
    args = parser.parse_args()
    try:
        result = verify_archive(args.archive)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(1, f'BLOCKED: {exc}\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__': main()
