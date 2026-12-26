#!/usr/bin/env python3
"""Community-reported scam gate for program entry.

Matches active programs and new candidates against BugBountyScam
community reports by company name (when present) and domain.
Shared platform domains are never used for domain matching.
Flagged active entries stay in the data, marked hidden with a
specific reason, evidence link, and report date. New flagged
candidates are rejected before they can enter the active list.
Paused or ended programs cannot return as active candidates.
"""
import argparse, hashlib, json, os, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
CACHE=ROOT/'data'/'scam-list.json'
FLAGS=ROOT/'data'/'scam-flags.json'
PROGRAMS=ROOT/'data'/'programs.json'
MANIFEST=ROOT/'data'/'manifest.json'
SOURCE=ROOT/'data'/'source.json'
README=ROOT/'README.md'
API=os.environ.get('SCAM_API_URL','https://bugbountyscam.com/api/posts')
SHARED={'atlassian.net','github.com','github.io','gitlab.com','google.com','docs.google.com','forms.gle','hackerone.com','bugcrowd.com','intigriti.com','yeswehack.com','immunefi.com','code4rena.com','sherlock.xyz','cantina.xyz','hats.finance','hackenproof.com','x.com','twitter.com','discord.com','discord.gg','telegram.org','t.me','medium.com','notion.so','notion.site','airtable.com','typeform.com','jotform.com','linktr.ee','bit.ly'}
MULTI_SUFFIX={'co.uk','com.au','co.jp','com.br','co.in','com.sg','co.nz'}

def name_key(v):
    return re.sub(r'[^a-z0-9]','',(v or '').lower())
def normalize_domain(v):
    v=(v or '').strip().lower()
    if not v: return ''
    if '@' in v and '://' not in v: v=v.rsplit('@',1)[-1]
    v=re.sub(r'^[a-z][a-z0-9+.-]*://','',v)
    v=v.split('/')[0].split('?')[0].split('#')[0].split(':')[0].strip().strip('.')
    if v.startswith('www.'): v=v[4:]
    return v if '.' in v else ''
def registered(d):
    p=d.split('.')
    if len(p)>=3 and '.'.join(p[-2:]) in MULTI_SUFFIX: return '.'.join(p[-3:])
    return '.'.join(p[-2:]) if len(p)>=2 else d
def is_shared(d):
    return any(d==s or d.endswith('.'+s) or registered(d)==s for s in SHARED)
def program_domains(p):
    vals=[p.get('url'),p.get('program_url'),p.get('website'),p.get('contact'),p.get('contact_url')]
    out=[]
    for v in vals:
        d=normalize_domain(v)
        if d and d not in out: out.append(d)
    return out
def entries_of(payload):
    if isinstance(payload,dict):
        for k in ('reports','posts','data','items','results'):
            if isinstance(payload.get(k),list): return payload[k]
        return [payload] if payload else []
    return payload if isinstance(payload,list) else []
def load_reports(offline=False):
    if not offline and os.environ.get('SCAM_OFFLINE')!='1':
        try:
            req=urllib.request.Request(API,headers={'User-Agent':'selfhosted-bounty scam gate','Accept':'application/json'})
            with urllib.request.urlopen(req,timeout=30) as r:
                payload=json.loads(r.read().decode('utf-8'))
            reports=entries_of(payload)
            if reports:
                CACHE.parent.mkdir(parents=True,exist_ok=True)
                CACHE.write_text(json.dumps({'source':'BugBountyScam community reports','api':API,'fetched_at':datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'reports':reports},indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
                return reports,'live'
        except Exception as e:
            print(f'warning: live report fetch failed ({e}); using cached reports',file=sys.stderr)
    if CACHE.exists():
        return entries_of(json.loads(CACHE.read_text(encoding='utf-8'))),'cache'
    raise SystemExit('no community reports available and no cache at data/scam-list.json')
def build_index(reports):
    by_name={}; by_domain={}
    for e in reports:
        if not isinstance(e,dict): continue
        for k in ('company','name','program','title'):
            nk=name_key(e.get(k))
            if nk and nk not in by_name: by_name[nk]=e
        d=normalize_domain(e.get('domain') or e.get('website') or e.get('program_url'))
        if d and not is_shared(d):
            by_domain.setdefault(d,e); by_domain.setdefault(registered(d),e)
    return by_name,by_domain
def find_match(p,index):
    by_name,by_domain=index
    nk=name_key(p.get('company') or p.get('name'))
    if nk and nk in by_name: return by_name[nk],'company name'
    for d in program_domains(p):
        if is_shared(d): continue
        parts=d.split('.')
        for i in range(len(parts)-1):
            cand='.'.join(parts[i:])
            if cand in by_domain: return by_domain[cand],f'domain {d}'
        if registered(d) in by_domain: return by_domain[registered(d)],f'domain {d}'
    return None,''
def flag_info(entry,matched_on,checked_at):
    rtype=entry.get('type') or entry.get('category') or 'scam'
    severity=entry.get('severity') or 'reported'
    domain=normalize_domain(entry.get('domain') or entry.get('website')) or 'the matched program'
    return {'status':'community-reported','visibility':'hidden','reason':f'Community-reported {rtype} report (severity: {severity}) for {domain}, matched on {matched_on}.','evidence_url':entry.get('evidence_url') or entry.get('link') or 'https://bugbountyscam.com' or entry.get('evidence_url') or entry.get('url') or entry.get('source_url') or '','report_date':entry.get('date') or entry.get('createdAt') or checked_at or entry.get('date') or entry.get('reported_at') or entry.get('created_at') or '','checked_at':checked_at,'source':'BugBountyScam community reports'}
def load_programs():
    data=json.loads(PROGRAMS.read_text(encoding='utf-8'))
    return data,(data if isinstance(data,list) else data.get('programs',[]))
def counts(programs):
    active=[p for p in programs if p.get('status')=='active']
    hidden=[p for p in active if (p.get('flag') or {}).get('visibility')=='hidden']
    paused=json.loads((PROGRAMS.parent/'paused.json').read_text(encoding='utf-8')) if (PROGRAMS.parent/'paused.json').exists() else []; paused=paused if isinstance(paused,list) else paused.get('programs',[])
    return active,hidden,paused
def update_counts(data,programs):
    PROGRAMS.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    import truth
    truth.generate(ROOT)
    active,hidden,paused=counts(programs)
    return len(active)-len(hidden)
def apply_gate(offline=False):
    reports,origin=load_reports(offline)
    index=build_index(reports)
    data,programs=load_programs()
    checked_at=datetime.now(timezone.utc).strftime('%Y-%m-%d')
    flagged=[]
    for p in programs:
        if p.get('status')!='active': continue
        entry,matched_on=find_match(p,index)
        if entry:
            info=flag_info(entry,matched_on,checked_at)
            p['hidden']=True; p['visibility']='hidden'; p['flag']=info
            flagged.append({'company':p.get('company'),'url':p.get('url'),'matched_on':matched_on,**info})
        elif p.get('hidden') and p.get('flag'):
            flagged.append({'company':p.get('company'),'url':p.get('url'),'matched_on':'recorded flag',**p['flag']})
    visible=update_counts(data,programs)
    active,hidden,paused=counts(programs)
    FLAGS.write_text(json.dumps({'source':'BugBountyScam community reports','checked_at':checked_at,'reports_origin':origin,'reports_checked':len(reports),'active_entries':len(active),'visible_active':visible,'hidden_flagged':len(hidden),'paused_entries':len(paused),'flagged':flagged},indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(f"scam gate applied ({origin}): active entries {len(active)}, visible {visible}, hidden flagged {len(hidden)}, paused {len(paused)}")
    for f in flagged: print('hidden:',f['company'],'|',f['reason'],'|',f['evidence_url'],'|',f['report_date'])
    return flagged
def check_active(offline=False):
    reports,origin=load_reports(offline)
    index=build_index(reports)
    data,programs=load_programs()
    problems=[]; hidden=[]
    for p in programs:
        if p.get('status')!='active': continue
        entry,matched_on=find_match(p,index)
        if entry and not p.get('hidden'):
            info=flag_info(entry,matched_on,datetime.now(timezone.utc).strftime('%Y-%m-%d'))
            problems.append(f"visible active entry matches a community report: {p.get('company')} | {info['reason']} | {info['evidence_url']} | {info['report_date']}")
        if p.get('hidden'):
            hidden.append(p)
            f=p.get('flag') or {}
            if not (f.get('reason') and f.get('evidence_url') and f.get('report_date')):
                problems.append(f"hidden entry lacks reason, evidence, or report date: {p.get('company')}")
    active,hidden_all,paused=counts(programs)
    print(f"scam gate check ({origin}): active entries {len(active)}, visible {len(active)-len(hidden_all)}, hidden flagged {len(hidden_all)}, paused {len(paused)}, reports {len(reports)}")
    for p in hidden: print('hidden:',p.get('company'))
    if problems:
        print('\n'.join(problems),file=sys.stderr); return 1
    return 0
def check_candidates(path,offline=False):
    reports,origin=load_reports(offline)
    index=build_index(reports)
    raw=json.loads(Path(path).read_text(encoding='utf-8'))
    cands=raw if isinstance(raw,list) else raw.get('candidates',[raw])
    data,programs=load_programs()
    inactive={name_key(p.get('company')):p for p in programs if p.get('status') in ('paused','ended')}
    inactive_domains={}
    for p in programs:
        if p.get('status') in ('paused','ended'):
            for d in program_domains(p):
                if not is_shared(d): inactive_domains[registered(d)]=p
    rc=0
    for c in cands:
        entry,matched_on=find_match(c,index)
        if entry:
            info=flag_info(entry,matched_on,datetime.now(timezone.utc).strftime('%Y-%m-%d'))
            print(f"REJECT candidate {c.get('company')}: {info['reason']} Evidence: {info['evidence_url']} Report date: {info['report_date']}",file=sys.stderr); rc=1; continue
        prior=inactive.get(name_key(c.get('company')))
        if not prior:
            for d in program_domains(c):
                if not is_shared(d) and registered(d) in inactive_domains: prior=inactive_domains[registered(d)]; break
        if prior and c.get('status','active')=='active':
            print(f"REJECT candidate {c.get('company')}: already recorded as {prior.get('status')} and cannot return as active without a new review.",file=sys.stderr); rc=1; continue
        print(f"OK candidate {c.get('company')}: no community-report match")
    return rc
def self_test():
    reports,origin=load_reports(offline=True)
    index=build_index(reports)
    cases=[({'company':'Example Flagged','url':'https://acceptmission.com/security'},True),({'company':'Kraken','url':'https://www.kraken.com/security'},False),({'company':'Across','url':'https://across.to'},False),({'company':'Tori','url':'https://tori.gg'},False),({'company':'Shared Host Example','url':'https://github.com/example/security'},False),({'company':'Shared Form Example','url':'https://docs.google.com/forms/example'},False)]
    for cand,should in cases:
        entry,matched_on=find_match(cand,index)
        print('self-test',cand['company'],'flagged' if entry else 'safe','expected','flagged' if should else 'safe')
        if bool(entry)!=should: return 1
    print('self-test passed using',origin,'reports:',len(reports))
    return 0
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--apply',action='store_true')
    ap.add_argument('--candidate')
    ap.add_argument('--self-test',action='store_true')
    ap.add_argument('--offline',action='store_true')
    a=ap.parse_args()
    if a.apply: apply_gate(a.offline); return 0
    if a.candidate: return check_candidates(a.candidate,a.offline)
    if a.self_test: return self_test()
    rc=check_active(a.offline); data,programs=load_programs(); update_counts(data,programs) if rc==0 and a.offline else None; return rc
if __name__=='__main__':
    raise SystemExit(main())
