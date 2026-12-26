import concurrent.futures, datetime, html, json, re, urllib.request
from machine import PLATFORM, classify_scope, extract_official, host, norm, paused, programs, save, today

def text_of(body):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<script.*?</script>|<style.*?</style>', ' ', body or '', flags=re.I | re.S))))

def check(p):
    url = p.get('url') or p.get('program_url') or ''
    if p.get('status') not in (None, 'active'):
        return 'status_not_active', ''
    if host(url) in PLATFORM:
        return 'platform_host', ''
    for f in ('valid_until', 'active_until'):
        if p.get(f) and p[f] < today():
            return 'stale_' + f, ''
    fs = (p.get('first_seen') or p.get('first_seen_at') or '')[:10] or None
    if fs and fs < (datetime.date.today() - datetime.timedelta(days=365)).isoformat():
        return 'stale_over_1_year', ''
    body = ''; status = 0; final = url; last = None
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'its-keiko-selfhosted-bounty/1.0'})
            with urllib.request.urlopen(req, timeout=12) as r:
                status = r.status; final = r.geturl(); body = r.read(600000).decode('utf-8', 'ignore')
            last = None; break
        except Exception as e:
            last = e; status = getattr(e, 'code', 0) or 0
    if status >= 400:
        return f'dead_http_{status}', body
    if last is not None and not body:
        return 'unreachable_official_page', body
    if host(final) in PLATFORM:
        return 'platform_redirect', body
    text = text_of(body); low = text.lower()
    if re.search(r'immunefi|hackerone|bugcrowd|intigriti|yeswehack|code4rena|sherlock|hats\.finance', url.lower() + ' ' + low):
        return 'platform_program', body
    if re.search(r'(bug bounty|bounty program|rewards program|program|programme)[^.]{0,60}(paused|suspended|closed|ended|on hold|discontinued|terminated)|(paused|suspended|closed|ended)[^.]{0,40}(bug bounty|bounty program)|no longer accepting|not accepting (new )?submissions|temporarily paused', low):
        return 'official_page_paused_or_closed', body
    safe, rewards = extract_official(body)
    amount = bool(re.search(r'(reward|bounty|payout|critical|high|medium|low)[^$€£]{0,80}(US\$|\$|€|£)\s?[\d,]+|(US\$|\$|€|£)\s?[\d,]+[^.]{0,80}(reward|bounty|payout)', text, re.I))
    paid = bool(rewards or amount or re.search(r'monetary reward|cash reward|rewards are paid|paid in (cash|usd|eur|gbp)|bounty reward|reward range|payout', low))
    existing = bool(p.get('rewards') or p.get('reward_range') not in (None, '', 'unknown'))
    if re.search(r'swag|merchandise|gift card', low) and not paid:
        return 'swag_or_gift_card_only', body
    if not paid and not existing:
        return 'no_official_paid_evidence', body
    scope = classify_scope(text) == 'defined' or p.get('scope') not in (None, '', 'unknown')
    contact = bool(re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+|security@|report a vulnerability|submit a report|contact us', low) or p.get('contact'))
    if not scope or not contact:
        return 'missing_official_scope_or_contact', body
    return '', body

def main():
    ps = programs(); pa = paused(); kept = []; moved = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        results = list(ex.map(check, ps))
    for p, (reason, body) in zip(ps, results):
        p['screened_at'] = today(); p['last_checked'] = today()
        if body:
            safe, rewards = extract_official(body); text = text_of(body); low = text.lower()
            if safe and p.get('safe_harbour') in (None, '', 'unknown'):
                p['safe_harbour'] = 'full'
            if rewards and not p.get('rewards'):
                p['rewards'] = rewards
            if classify_scope(text) == 'defined':
                p['scope'] = 'defined'
            m = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', text)
            if m and not p.get('contact'):
                p['contact'] = m.group(0)
            if re.search(r'\bkyc\b|identity verification', low):
                p['kyc'] = 'required'
            else:
                p.setdefault('kyc', 'unknown')
        if reason:
            p['status'] = 'paused'; p['screen_reason'] = reason; moved.append(p)
        else:
            p['status'] = 'active'; p.pop('screen_reason', None)
            p['active_until'] = (datetime.date.today() + datetime.timedelta(days=60)).isoformat()
            fs = (p.get('first_seen') or p.get('first_seen_at') or '')[:10] or None
            p['valid_until'] = (datetime.date.fromisoformat(fs) + datetime.timedelta(days=365)).isoformat() if fs else (datetime.date.today() + datetime.timedelta(days=365)).isoformat()
            kept.append(p)
    known = {(norm(x.get('company')), host(x.get('url') or x.get('program_url'))) for x in pa}
    pa = pa + [p for p in moved if (norm(p.get('company')), host(p.get('url') or p.get('program_url'))) not in known]
    save('programs.json', kept); save('paused.json', pa)
    reasons = {}
    for p in moved:
        reasons[p['screen_reason']] = reasons.get(p['screen_reason'], 0) + 1
    report = {'generated_at': today(), 'checked': len(ps), 'kept_active': len(kept), 'moved_paused': len(moved), 'reasons': reasons, 'moved': [{'company': p.get('company'), 'reason': p['screen_reason']} for p in moved]}
    save('screen-report.json', report); print(json.dumps(report, indent=2)); return 0

if __name__ == '__main__':
    raise SystemExit(main())
