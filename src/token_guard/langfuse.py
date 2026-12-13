"""Offline Langfuse enriched JSONL -> Arthrun static evidence bundle.
Explicit attempt traces. No network, invoice or quality certification.
"""
import argparse
from collections import defaultdict
from decimal import Decimal
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import sys
import zlib

from token_guard.core import Event, Invalid, exact, identity, money, fingerprint, decimal_context
from token_guard.evaluate import validate_manifest
from token_guard.readiness import readiness


def object_pairs(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise Invalid('duplicate JSON property')
        obj[k] = v
    return obj


def invalid_constant(_):
    raise Invalid('non-finite JSON number')


def load_json(s):
    return json.loads(s, parse_float=Decimal, parse_constant=invalid_constant,
                      object_pairs_hook=object_pairs)


def rows(path):
    opener = gzip.open if str(path).endswith('.gz') else open
    with opener(path, 'rt', encoding='utf-8-sig') as f:
        result = [load_json(line) for line in f if line.strip()]
    if any(not isinstance(r, dict) for r in result):
        raise Invalid('JSONL records must be objects')
    return result


def read_exports(manifests, root, project):
    """Read locally mirrored full object keys. No directory discovery or downloads.

    Size/count checks detect incomplete local transfers, not forged manifests or
    records absent from Langfuse. Conflicting updates across windows fail closed.
    """
    root = Path(root).resolve()
    output = {'observations_v2': [], 'scores': []}
    receipts = []
    for manifest_path in manifests:
        raw = Path(manifest_path).read_bytes()
        m = load_json(raw.decode('utf-8-sig'))
        if not isinstance(m, dict) or type(m.get('version')) is not int or m['version'] != 1:
            raise Invalid('unsupported Langfuse manifest version')
        if m.get('projectId') != project:
            raise Invalid('Langfuse manifest project mismatch')
        files = m.get('files')
        if not isinstance(files, list) or not files:
            raise Invalid('manifest files required')
        tables, keys, file_receipts = set(), set(), []
        for f in files:
            if not isinstance(f, dict):
                raise Invalid('invalid manifest file')
            key, table = f.get('key'), f.get('table')
            # Reject ambiguous Windows/URL paths even when running on POSIX.
            if (not isinstance(key, str) or not key or '\\' in key or ':' in key
                    or key.startswith('/') or any(p in ('', '.', '..') for p in key.split('/'))):
                raise Invalid('unsafe export object key')
            if key in keys:
                raise Invalid('duplicate manifest object key')
            keys.add(key)
            if not isinstance(table, str):
                raise Invalid('invalid manifest table')
            tables.add(table)
            # A dual-layout export also lists legacy files. Do not mix layouts.
            if table in {'traces', 'observations'}:
                continue
            if table not in output:
                raise Invalid('unsupported export table')
            if (f.get('fileType') != 'JSONL' or type(f.get('compressed')) is not bool
                    or f.get('format') != ('jsonl-gzip' if f['compressed'] else 'jsonl-raw')):
                raise Invalid('only JSONL/gzip manifest files are supported')
            expected_suffix = '.jsonl.gz' if f['compressed'] else '.jsonl'
            if not key.endswith(expected_suffix):
                raise Invalid('manifest compression/extension mismatch')
            size, count = f.get('sizeBytes'), f.get('rowCount')
            if type(size) is not int or size < 0 or type(count) is not int or count < 0:
                raise Invalid('manifest sizeBytes and rowCount required')
            local = (root / key).resolve()
            if not local.is_relative_to(root):
                raise Invalid('export object escapes root')
            data = local.read_bytes()
            if len(data) != size:
                raise Invalid('manifest file size mismatch')
            records = rows(local)
            if len(records) != count:
                raise Invalid('manifest row count mismatch')
            if any(r.get('project_id') != project for r in records):
                raise Invalid('export file project mismatch')
            output[table].extend(records)
            file_receipts.append(dict(key=key, table=table, rows=count,
                                      sha256=hashlib.sha256(data).hexdigest()))
        declared = m.get('tables')
        if (not isinstance(declared, list) or any(not isinstance(t, str) for t in declared)
                or set(declared) != tables or not set(output).issubset(tables)):
            raise Invalid('manifest must include observations_v2 and scores tables')
        receipts.append(dict(manifest_sha256=hashlib.sha256(raw).hexdigest(), files=file_receipts))
    return output['observations_v2'], output['scores'], receipts


def index(records, project):
    result = {}
    for r in records:
        if not isinstance(r, dict) or 'project_id' not in r:
            raise Invalid('record missing project identity')
        if r['project_id'] != project:
            continue
        k = identity(r.get('id'))
        if k in result and result[k] != r:
            raise Invalid('conflicting duplicate record ID')
        result[k] = r
    return result


def usd(value):
    if value is None:
        return None
    return format(money(value), 'f')


def timestamp(value):
    if not isinstance(value, str):
        raise Invalid('observation timestamp required')
    try:
        # Langfuse JSONL uses UTC strings without an explicit offset.
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.utcoffset() is not None:
            from datetime import timezone
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed
    except ValueError:
        raise Invalid('invalid observation timestamp') from None


def generation_cost(g, zero_verified):
    total = usd(g.get('total_cost'))
    details = g.get('cost_details')
    if details is not None:
        if not isinstance(details, dict):
            raise Invalid('cost_details must be an object')
        for v in details.values():
            money(v)
        if 'total' in details and total is not None and money(details['total']) != money(total):
            raise Invalid('cost_details total disagrees with total_cost')
    # Langfuse emits zero when cost is absent. Never silently interpret it as free.
    if total is not None and money(total) == 0 and not zero_verified:
        return None, 'zero_cost_unverified'
    return total, None


@decimal_context
def make_bundle(observations, scores, config):
    exact(config, {'schema', 'project_id', 'score_name', 'manifest', 'groups',
                   'group_certification', 'quality_verification', 'cost_scope',
                   'attempts_complete', 'attempts'})
    if type(config['schema']) is not int or config['schema'] != 1:
        raise Invalid('unsupported bridge schema')
    project = identity(config['project_id'])
    score_name = config['score_name']
    if not isinstance(score_name, str) or not score_name.strip():
        raise Invalid('expected score name required')
    manifest = config['manifest']
    validate_manifest(manifest)
    if config['attempts_complete'] is not True:
        raise Invalid('explicit all-attempt coverage attestation required')
    if not isinstance(config['attempts'], list) or not config['attempts']:
        raise Invalid('explicit attempt map required')
    obs = index(observations, project)
    scr = index(scores, project)
    by_trace = defaultdict(list)
    for r in obs.values():
        by_trace[identity(r.get('trace_id'))].append(r)
    events, provenance, notes = [], [], []
    seen_trace, seen_position, used_scores, event_ids = set(), set(), set(), set()
    label_by_task = {}
    coverage = defaultdict(list)
    for a in config['attempts']:
        exact(a, {'trace_id','policy','task','attempt','terminal','runtime_sha256',
                  'label_revision','runtime_label_revision','overhead','score_id',
                  'zero_provider_cost_verified'})
        trace, policy, task = (identity(a[k]) for k in ('trace_id','policy','task'))
        if trace in seen_trace:
            raise Invalid('one trace cannot represent multiple attempts')
        seen_trace.add(trace)
        if task not in manifest['tasks'] or policy not in manifest['policies']:
            raise Invalid('attempt outside manifest')
        pos = (policy, task, a['attempt'])
        if type(a['attempt']) is not int or a['attempt'] < 0 or pos in seen_position:
            raise Invalid('invalid or duplicate attempt position')
        seen_position.add(pos)
        if type(a['terminal']) is not bool or type(a['zero_provider_cost_verified']) is not bool:
            raise Invalid('flags must be boolean')
        coverage[policy,task].append((a['attempt'], a['terminal']))
        label = identity(a['label_revision'])
        if label != a['runtime_label_revision'] or label_by_task.setdefault(task,label) != label:
            raise Invalid('inconsistent label revision for matched task')
        if a['runtime_sha256'] != manifest['tasks'][task]:
            raise Invalid('runtime input does not match frozen manifest')
        related = by_trace.get(trace, [])
        gens = [r for r in related if r.get('type') == 'GENERATION']
        if not gens:
            raise Invalid('unsupported trace: require at least one generation per attempt')
        g = gens[0]
        for generation in gens:
            if not generation.get('end_time'):
                raise Invalid('unfinished generation')
            if timestamp(generation.get('end_time')) < timestamp(generation.get('start_time')):
                raise Invalid('generation end precedes start')
        # Multiple provider observations are additive only if none contains another
        # generation. Reject missing parents/cycles: allocation cannot be inferred.
        related_ids = {r['id']: r for r in related}
        for row in related:
            parent, visited = row.get('parent_observation_id'), {row['id']}
            while parent:
                if parent in visited or parent not in related_ids:
                    raise Invalid('incomplete or cyclic observation hierarchy')
                visited.add(parent)
                ancestor = related_ids[parent]
                if row in gens and ancestor.get('type') == 'GENERATION':
                    raise Invalid('nested generations require explicit cost allocation')
                parent = ancestor.get('parent_observation_id')
        # Never sum a trace total and its children. More complex traces need an
        # independently justified allocation model, not a guessed sum.
        for r in related:
            if r.get('type') != 'GENERATION':
                if r.get('total_cost') is not None:
                    money(r['total_cost'])
                if r.get('cost_details') is not None and not isinstance(r['cost_details'], dict):
                    raise Invalid('cost_details must be an object')
                if (r.get('type') not in {'SPAN','EVENT'} or
                        r.get('total_cost') not in (None, 0, Decimal(0)) or
                        any(money(v) != 0 for v in (r.get('cost_details') or {}).values())):
                    raise Invalid('unsupported additional cost-bearing/complex observation')
        costs = []
        for generation in gens:
            value, code = generation_cost(generation, a['zero_provider_cost_verified'])
            costs.append(value)
            if code:
                notes.append({'event_id':generation['id'], 'code':code})
        total = (format(sum((money(v) for v in costs), Decimal(0)), 'f')
                 if all(v is not None for v in costs) else None)
        event_id = g['id'] if len(gens) == 1 else trace
        if event_id in event_ids:
            raise Invalid('colliding attempt event identities')
        event_ids.add(event_id)
        models = {identity(row.get('provided_model_name')) for row in gens}
        if len(gens) > 1:
            notes.append({'event_id':event_id, 'code':'aggregated_generations',
                          'observation_ids':[row['id'] for row in gens]})
        if total is None:
            notes.append({'event_id':g['id'],'code':'provider_cost_unknown'})
        exact(a['overhead'], {'verification','human','tools','infrastructure'})
        overhead = {k:usd(v) for k,v in a['overhead'].items()}
        if any(v is None for v in overhead.values()):
            notes.append({'event_id':g['id'],'code':'overhead_unknown'})
        verification = 'incomplete'
        if a['score_id'] is not None:
            sid = identity(a['score_id'])
            if not a['terminal'] or sid in used_scores or sid not in scr:
                raise Invalid('score must bind uniquely to a terminal attempt')
            s = scr[sid]
            if (s.get('trace_id') != trace or s.get('observation_id') not in (None,'') or
                s.get('session_id') not in (None,'') or s.get('dataset_run_id') not in (None,'') or
                s.get('name') != score_name or s.get('data_type') != 'BOOLEAN' or
                s.get('source') not in {'API','ANNOTATION','EVAL'} or
                type(s.get('value')) not in (int, Decimal) or s['value'] not in (0,1)):
                raise Invalid('score is not the selected trace-level binary verification')
            used_scores.add(sid)
            verification = 'passed' if s['value'] == 1 else 'failed'
        elif a['terminal']:
            notes.append({'event_id':g['id'],'code':'terminal_quality_unknown'})
        # Langfuse totals may be priced estimates. The provider-specific token
        # schema and cache categories are intentionally not reconstructed here.
        event = Event(event_id=event_id, manifest_sha256=fingerprint(manifest),
                      workflow=manifest['workflow'], policy=policy, task=task,
                      attempt=a['attempt'], model=next(iter(models)) if len(models) == 1 else 'langfuse-multi-model',
                      usage=None, usage_evidence='estimate', cost_evidence='estimate',
                      price_revision=None, provider_cost=total, overhead=overhead,
                      verification=verification, verifier=manifest['verifier'],
                      terminal=a['terminal'], synthetic=manifest['synthetic'])
        events.append(event.to_dict())
        provenance.append({'event_id':event_id,'task':task,
                           'source_sha256':manifest['tasks'][task],
                           'runtime_sha256':a['runtime_sha256'],
                           'label_revision':label,'runtime_label_revision':a['runtime_label_revision']})
    for p in manifest['policies']:
        for t in manifest['tasks']:
            entries=sorted(coverage[p,t])
            if not entries or [n for n,_ in entries]!=list(range(len(entries))) or any(end for _,end in entries[:-1]) or not entries[-1][1]:
                raise Invalid('incomplete population or attempt sequence')
    unmapped = set(by_trace) - seen_trace
    if unmapped:
        notes.append({'code':'unmapped_traces', 'count':len(unmapped)})
    evidence = {'schema':1,'comparison':'static','executions':provenance,
                'groups':config['groups'],'group_certification':config['group_certification'],
                'quality_verification':config['quality_verification'],'cost_scope':config['cost_scope'],
                'decisions':[],'alternatives':[]}
    return {'manifest':manifest,'events':events,'prices':[],'evidence':evidence}, notes


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--observations',action='append',help='observation JSONL[.gz]; repeat for windows')
    p.add_argument('--scores',action='append',help='score JSONL[.gz]; repeat for windows')
    p.add_argument('--export-manifest',action='append',help='local Langfuse run manifest; repeat for windows')
    p.add_argument('--export-root',help='local mirror root; files addressed by full manifest object key')
    p.add_argument('--mapping',required=True,help='explicit attempt and evidence mapping JSON')
    p.add_argument('--out',required=True,help='new Arthrun bundle JSON; will not overwrite')
    a=p.parse_args(argv)
    if a.export_manifest:
        if not a.export_root or a.observations or a.scores:
            p.error('use --export-manifest with --export-root, without direct JSONL inputs')
    elif not a.observations or not a.scores or a.export_root:
        p.error('supply --observations and --scores, or --export-manifest and --export-root')
    try:
        config = load_json(Path(a.mapping).read_text(encoding='utf-8-sig'))
        receipts = []
        if a.export_manifest:
            observations, scores, receipts = read_exports(a.export_manifest, a.export_root, config['project_id'])
        else:
            observations = [r for file in a.observations for r in rows(file)]
            scores = [r for file in a.scores for r in rows(file)]
        bundle, notes=make_bundle(observations, scores, config)
        check = readiness(bundle['manifest'], [Event.from_dict(e) for e in bundle['events']], {}, bundle['evidence'])
        encoded=json.dumps(bundle,indent=2,allow_nan=False)+'\n'
        with Path(a.out).open('x',encoding='utf-8') as f:
            f.write(encoded)
        print(json.dumps({'status':'bundle_written','events':len(bundle['events']),
                          'cost_evidence':'estimate','notes':notes,
                          'manifest_receipts':receipts,
                          'readiness':check,
                          'limitations':'Translation is not certification. Zero/missing costs remain unknown; mapping and external evidence are caller attestations.'},indent=2))
        return 0
    except (Invalid, OSError, ValueError, TypeError, KeyError, AttributeError, EOFError, zlib.error) as exc:
        # Do not echo raw input, filenames, or JSON parser excerpts into logs.
        detail = str(exc) if isinstance(exc, Invalid) else type(exc).__name__
        print(f'Import blocked: {detail}',file=sys.stderr)
        return 2

if __name__=='__main__':
    raise SystemExit(main())
