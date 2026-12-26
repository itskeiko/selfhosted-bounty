#!/usr/bin/env python3
"""Screening, collector, audit, recheck, scope and entry gate for its-keiko."""
import argparse,html, datetime, json, re, sys, urllib.request
from pathlib import Path
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'data'
PLATFORM={'hackerone.com','bugcrowd.com','intigriti.com','yeswehack.com','github.com','gitlab.com','google.com','docs.google.com','forms.gle'}
def load(name,default):
 p=DATA/name
 return json.loads(p.read_text()) if p.exists() else default
def save(name,obj): (DATA/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
def programs():
 d=load('programs.json',[]); return d if isinstance(d,list) else d.get('programs',[])
def paused():
 d=load('paused.json',[]); return d if isinstance(d,list) else d.get('programs',[])
def host(u): return (urlparse(u or '').hostname or '').lower().removeprefix('www.')
def norm(s): return re.sub(r'[^a-z0-9]','',(s or '').lower())
def today(): return datetime.date.today().isoformat()
def fetch(url,timeout=12):
 req=urllib.request.Request(url,headers={'User-Agent':'its-keiko-selfhosted-bounty/1.0'})
 with urllib.request.urlopen(req,timeout=timeout) as r: return r.status,r.read(400000).decode('utf-8','ignore')
def classify_scope(text):
 t=(text or '').lower()
 if any(x in t for x in ('in scope','in-scope','scope:','targets')): return 'defined'
 if any(x in t for x in ('out of scope','no scope')): return 'not-defined'
 return 'unknown'
def entry_gate(c):
 reasons=[]; url=c.get('url') or c.get('program_url') or ''; h=host(url)
 if not url.startswith('https://'): reasons.append('official URL must use https')
 if h in PLATFORM: reasons.append('platform-hosted programs are not self-hosted')
 if c.get('swag_only'): reasons.append('swag-only programs are rejected')
 if not (c.get('paid') or c.get('reward') or c.get('rewards') or c.get('paid_promise')): reasons.append('an official paid promise is required')
 key=norm(c.get('company')); known={norm(p.get('company')) for p in programs()+paused()}; hosts={host(p.get('url') or p.get('program_url')) for p in programs()+paused()}
 if key and key in known: reasons.append('already known in active or paused entries')
 if h and h in hosts: reasons.append('domain already known in active or paused entries')
 flags=load('scam-flags.json',{}); flagged={norm(x.get('company')) for x in flags.get('flagged',[])}
 if key in flagged: reasons.append('community-reported flag blocks entry')
 return reasons
def audit():
 ps=programs(); pa=paused(); errors=[]; seen=set()
 for p in ps+pa:
  k=(norm(p.get('company')),host(p.get('url') or p.get('program_url')))
  if k in seen: errors.append(f"duplicate entry: {p.get('company')}")
  seen.add(k)
  u=p.get('url') or p.get('program_url') or ''
  if u and not u.startswith('https://'): errors.append(f"non-https URL: {p.get('company')}")
 hidden=[p for p in ps if (p.get('flag') or {}).get('visibility')=='hidden']
 for p in hidden:
  f=p.get('flag') or {}
  if not (f.get('reason') and f.get('evidence_url') and f.get('report_date')): errors.append(f"hidden entry lacks flag evidence: {p.get('company')}")
 report={'generated_at':today(),'active_entries':len(ps),'visible_active':len(ps)-len(hidden),'hidden_flagged':len(hidden),'paused':len(pa),'full_safe_harbour':sum(1 for p in ps if p.get('safe_harbour')=='full'),'safe_harbour_unknown':sum(1 for p in ps if not p.get('safe_harbour') or p.get('safe_harbour')=='unknown'),'empty_reward_table':sum(1 for p in ps if not p.get('rewards')),'missing_last_checked':sum(1 for p in ps if not p.get('last_checked')),'guardianx':{'active':any(norm(p.get('company'))=='guardianx' for p in ps),'paused':any(norm(p.get('company'))=='guardianx' for p in pa),'flagged':any(norm(x.get('company'))=='guardianx' for x in load('scam-flags.json',{}).get('flagged',[]))},'errors':errors}
 save('audit-report.json',report); print(json.dumps(report,indent=2)); return 1 if errors else 0
def validate_audit():
 r=load('audit-report.json',None)
 if not r: print('audit report missing'); return 1
 if r.get('errors'): print('audit errors present'); return 1
 if r.get('active_entries')!=len(programs()) or r.get('paused')!=len(paused()): print('audit counts drifted'); return 1
 print('audit report valid'); return 0
def discover(dry=False):
 state=load('discovery-state.json',{'seen':[]}); seen=set(state.get('seen',[])); added=[]; held=[]
 try:
  _,body=fetch('https://raw.githubusercontent.com/projectdiscovery/public-bugbounty-programs/main/chaos-bugbounty-list.json',20); items=json.loads(body).get('programs',[])
 except Exception as e: print(f'source unavailable: {e}'); items=[]
 for it in items[:400]:
  url=it.get('url') or ''; name=it.get('name') or host(url)
  if not url or url in seen: continue
  seen.add(url); c={'company':name,'url':url,'paid_promise':bool(it.get('bounty')),'swag_only':bool(it.get('swag') and not it.get('bounty'))}
  if entry_gate(c): continue
  page=''
  try: _,page=fetch(url,10); ok=bool(re.search(r'monetary reward|cash reward|rewards are paid|bounty reward|reward range|payout|(reward|bounty)[^$€£]{0,80}(US\$|\$|€|£)\s?[\d,]+',page,re.I)) and not re.search(r'(bug bounty|bounty program|program)[^.]{0,60}(paused|suspended|closed|ended|on hold|discontinued)|no longer accepting|not accepting (new )?submissions',page,re.I) and classify_scope(page)=='defined' and bool(re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+|security@|report a vulnerability|submit a report|contact us',page,re.I)) and not re.search(r'swag.only',page,re.I)
  except Exception: ok=False
  entry={'company':name,'url':url,'status':'active' if ok else 'paused','program_type':'self-hosted','safe_harbour':'unknown','scope_status':classify_scope(page),'first_seen_at':today(),'last_checked':today(),'active_until':(datetime.date.today()+datetime.timedelta(days=60)).isoformat(),'valid_until':(datetime.date.today()+datetime.timedelta(days=365)).isoformat(),'source_notice':'Discovered from a public candidate list and checked against the official company page.'}
  (added if ok else held).append(entry)
  if len(added)+len(held)>=20: break
 state={'seen':sorted(seen)[-5000:],'last_run':today(),'added':[x['company'] for x in added],'held_in_paused':[x['company'] for x in held]}
 print(json.dumps(state,indent=2))
 if dry: return 0
 save('discovery-state.json',state)
 if added: save('programs.json',added+programs())
 if held: save('paused.json',held+paused())
 return 0
def extract_official(body): text=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'<script.*?</script>|<style.*?</style>',' ',body or '',flags=re.I|re.S)))); low=text.lower(); safe=any(any(x in low[max(0,m.start()-400):m.end()+400] for x in ('legal action','not pursue','will not pursue','no legal','good faith','protected')) for m in re.finditer(r'safe harbou?r',low)); amount=r'((?:US\$|\$|€|£)\s?[\d,]+(?:\.\d+)?(?:\s?(?:CAD|USD|EUR|GBP))?|[\d,]+(?:\.\d+)?\s?(?:CAD|USD|EUR|GBP))'; rewards={sev:re.sub(r'\s+',' ',m.group(1)).strip() for sev in ('critical','high','medium','low','informational') for m in [re.search(r'\b'+sev+r'\b[^$€£\d]{0,80}'+amount,text,re.I) or re.search(amount+r'[^a-z]{0,40}\b'+sev+r'\b',text,re.I)] if m}; return safe,(rewards if len(rewards)>=2 else {})
def collector(limit=60):
 all_ps=programs(); state=load('collector-state.json',{}); visible=[p for p in all_ps if (p.get('flag') or {}).get('visibility')!='hidden']; visible.sort(key=lambda p:((state.get(p.get('company')) or {}).get('checked_at') or '',p.get('company') or '')); ps=visible[:limit]; changes=[]; errors=0; filled_safe=[]; filled_rewards=[]
 for p in ps:
  h=host(p.get('url')); rec={'checked_at':today()}
  for label,url in [('security_txt',f'https://{h}/.well-known/security.txt'),('program_page',p.get('url'))]:
   try:
    _,body=fetch(url,10); low=body.lower()
    rec[label]={'reward':bool(re.search(r'reward|bounty|payout',low)),'scope':classify_scope(body),'safe_harbour':'full' if 'safe harbour' in low or 'safe harbor' in low else 'unknown','contact':bool(re.search(r'contact|security@|mailto:',low)),'kyc':bool(re.search(r'\bkyc\b|identity verification',low))}
   except Exception as e: rec[label]={'error':type(e).__name__}; errors+=1
  if state.get(p.get('company'))!=rec: changes.append(p.get('company'))
  safe,rewards=extract_official(body) if 'body' in locals() and 'error' not in rec.get('program_page',{}) else (False,{}); was=p.get('safe_harbour') in (None,'','unknown'); p.update({'safe_harbour':'full'}) if safe and was else None; filled_safe.append(p.get('company')) if safe and was else None; had=bool(p.get('rewards')); p.update({'rewards':rewards}) if rewards and not had else None; filled_rewards.append(p.get('company')) if rewards and not had else None; state[p.get('company')]=rec
 if errors>len(ps): print('collector stopped: too many fetch errors, previous data kept'); return 1
 save('programs.json',all_ps) if filled_safe or filled_rewards else None; save('collector-state.json',state); save('collector-changes.json',{'generated_at':today(),'changed':changes,'filled_safe_harbour':filled_safe,'filled_rewards':filled_rewards}); print(f'collector checked {len(ps)} programs, {len(changes)} changed'); return 0
def recheck(limit=60):
 out={}
 for p in programs()[:limit]:
  try: status,_=fetch(p.get('url'),10); out[p.get('company')]={'status':status,'checked_at':today()}
  except Exception as e: out[p.get('company')]={'error':type(e).__name__,'checked_at':today()}
 save('recheck-state.json',out); print(f'rechecked {len(out)} programs; paused and flagged entries were not reactivated'); return 0
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('command',choices=['audit','validate-audit','discover','collector','recheck','scope','entry-gate']); ap.add_argument('--dry-run',action='store_true'); ap.add_argument('--limit',type=int,default=60); ap.add_argument('--text',default=''); ap.add_argument('--candidate',default='')
 a=ap.parse_args()
 if a.command=='audit': return audit()
 if a.command=='validate-audit': return validate_audit()
 if a.command=='discover': return discover(a.dry_run)
 if a.command=='collector': return collector(a.limit)
 if a.command=='recheck': return recheck(a.limit)
 if a.command=='scope': print(classify_scope(a.text)); return 0
 c=json.loads(Path(a.candidate).read_text()); reasons=entry_gate(c); print(json.dumps({'accepted':not reasons,'reasons':reasons},indent=2)); return 0 if not reasons else 1
if __name__=='__main__': sys.exit(main())
