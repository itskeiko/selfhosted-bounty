#!/usr/bin/env python3
"""Single-source website bundle + repo/website sync validator."""
import argparse, copy, hashlib, json, time, urllib.request
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data'
def load(name):
    return json.loads((DATA / name).read_text())
def fresh_key(p):
    return str(p.get('added_at_utc') or p.get('first_seen_at') or p.get('first_seen') or p.get('last_checked') or '')
def has_table(p):
    table = p.get('payout_table') or p.get('rewards') or {}
    return any(isinstance(v, (int, float)) and v > 0 for v in table.values()) if isinstance(table, dict) else bool(table)
def build():
    active, paused, manifest = load('programs.json'), load('paused.json'), load('manifest.json')
    checksum = hashlib.sha256((DATA / 'programs.json').read_bytes()).hexdigest()
    if checksum != manifest.get('programs_sha256'):
        raise SystemExit(f"manifest checksum mismatch: {checksum} != {manifest.get('programs_sha256')}")
    def prep(rows, status):
        out = []
        for row in rows:
            p = dict(row); p['status'] = status
            p['visibility'] = 'paused' if status == 'paused' else ('hidden' if (p.get('flag') or {}).get('visibility') == 'hidden' else 'visible')
            out.append(p)
        return sorted(out, key=lambda p: (fresh_key(p), str(p.get('company', '')).lower()), reverse=True)
    act, pau = prep(active, 'active'), prep(paused, 'paused')
    counts = {'active': len(act), 'visible_active': sum(p['visibility'] == 'visible' for p in act), 'hidden_flagged': sum(p['visibility'] == 'hidden' for p in act), 'paused': len(pau), 'total': len(act) + len(pau)}
    for key, value in counts.items():
        if manifest.get(key) != value:
            raise SystemExit(f'manifest {key} mismatch: {manifest.get(key)} != {value}')
    safe = Counter(str(p.get('safe_harbour') or 'unknown') for p in act)
    reward = {'with_table': sum(has_table(p) for p in act), 'empty_table': sum(not has_table(p) for p in act), 'with_range': sum(bool(p.get('max_payout') or p.get('reward_range')) for p in act), 'max_payout': max((p.get('max_payout') or 0) for p in act)}
    return {'schema': 'itskeiko-website-data/1', 'generated_at_utc': manifest.get('generated_at_utc'), 'programs_sha256': checksum, 'counts': counts, 'full_safe_harbor': safe.get('full', 0), 'safe_harbour': dict(sorted(safe.items())), 'reward': reward, 'programs': act + pau}
def validate(payload, expected):
    errors = []
    if not isinstance(payload, dict):
        return ['payload is not an object with counts/checksum/programs']
    for key in ('generated_at_utc', 'programs_sha256', 'counts', 'full_safe_harbor', 'safe_harbour', 'reward'):
        if payload.get(key) != expected.get(key):
            errors.append(f"{key}: website={payload.get(key)!r} repo={expected.get(key)!r}")
    got, want = payload.get('programs') or [], expected['programs']
    if len(got) != len(want):
        errors.append(f'programs length: website={len(got)} repo={len(want)}')
    for i, (g, w) in enumerate(zip(got, want)):
        for key in ('company', 'url', 'status', 'visibility', 'safe_harbour', 'payout_table', 'min_payout', 'max_payout', 'currency'):
            if g.get(key) != w.get(key):
                errors.append(f"programs[{i}].{key}: website={g.get(key)!r} repo={w.get(key)!r}"); break
        if len(errors) >= 20:
            break
    seen_paused = False
    for p in got:
        if p.get('status') == 'paused':
            seen_paused = True
        elif seen_paused and p.get('status') == 'active':
            errors.append('fresh order: active program appears after paused'); break
    return errors
def self_test(expected):
    bad = copy.deepcopy(expected); bad['counts']['active'] += 1; bad['programs_sha256'] = '0' * 64
    paused = next(p for p in bad['programs'] if p['status'] == 'paused')
    bad['programs'].remove(paused); paused['status'] = 'active'; bad['programs'].insert(0, paused)
    errors = validate(bad, expected)
    print('self-test mismatch caught:')
    [print(' -', e) for e in errors[:6]]
    if not errors:
        raise SystemExit('self-test FAILED: validator accepted a mutated payload')
def check_url(url, expected, retries):
    errors = ['not checked']
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'itskeiko-sync-validator'})
            with urllib.request.urlopen(req, timeout=30) as res:
                payload = json.loads(res.read()); etag = (res.headers.get('ETag') or '').strip('"').removeprefix('W/')
            errors = validate(payload, expected)
            if etag != expected['programs_sha256']:
                errors.append(f"ETag: website={etag!r} repo={expected['programs_sha256']!r}")
        except Exception as exc:
            errors = [f'fetch failed: {exc}']
        if not errors:
            print(f"website sync OK: {expected['counts']} checksum={expected['programs_sha256']}"); return
        if attempt < retries:
            print(f"sync mismatch (attempt {attempt + 1}), retrying:", '; '.join(errors[:3])); time.sleep(15)
    print('website sync MISMATCH:'); [print(' -', e) for e in errors]; raise SystemExit(1)
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--check-url')
    ap.add_argument('--retries', type=int, default=0)
    ap.add_argument('--self-test', action='store_true')
    args = ap.parse_args(); expected = build()
    if args.self_test:
        self_test(expected)
    if args.check:
        current = load('website.json') if (DATA / 'website.json').exists() else None
        errors = validate(current, expected) if current else ['data/website.json missing']
        if current != expected and not errors:
            errors = ['data/website.json differs from generated bundle']
        if errors:
            print('website bundle MISMATCH:'); [print(' -', e) for e in errors]; raise SystemExit(1)
        print(f"website bundle OK: {expected['counts']}")
    if args.check_url:
        check_url(args.check_url, expected, args.retries)
    if not (args.check or args.check_url or args.self_test):
        (DATA / 'website.json').write_text(json.dumps(expected, indent=2, ensure_ascii=False) + '\n')
        print(f"wrote data/website.json: {expected['counts']} checksum={expected['programs_sha256']}")
if __name__ == '__main__':
    main()
