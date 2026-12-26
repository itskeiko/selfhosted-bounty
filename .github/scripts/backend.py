#!/usr/bin/env python3
"""Program Score, stats, picks, history, filters, sync and CLI tools for its-keiko."""
import argparse, collections, datetime, hashlib, json, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'data'
def load(name,default):
 p=DATA/name
 return json.loads(p.read_text()) if p.exists() else default
def save(name,obj): (DATA/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
def programs():
 d=load('programs.json',[]); return d if isinstance(d,list) else d.get('programs',[])
def visible(ps): return [p for p in ps if (p.get('flag') or {}).get('visibility')!='hidden']
def score(p):
 reward=40 if p.get('rewards') else 20
 harbour=25 if p.get('safe_harbour')=='full' else 10 if p.get('safe_harbour') not in (None,'','unknown') else 0
 contact=15 if p.get('contact') or p.get('contact_email') else 0
 active=10 if p.get('status','active')=='active' else 0
 depth=min(10,len(p.get('rewards') or [])*2)
 return {'company':p.get('company'),'url':p.get('url'),'score':reward+harbour+contact+active+depth,'parts':{'reward':reward,'safe_harbour':harbour,'contact':contact,'active':active,'table_depth':depth}}
def generate():
 ps=programs(); vis=visible(ps); pa=load('paused.json',[]); today=datetime.date.today().isoformat()
 scores=sorted((score(p) for p in vis),key=lambda x:-x['score'])
 save('scores.json',{'generated_at':today,'formula':{'reward':40,'safe_harbour':25,'contact':15,'active':10,'table_depth':10},'programs':scores})
 stats={'generated_at':today,'active_entries':len(ps),'visible_active':len(vis),'hidden_flagged':len(ps)-len(vis),'paused':len(pa),'full_safe_harbour':sum(1 for p in ps if p.get('safe_harbour')=='full'),'safe_harbour_unknown':sum(1 for p in ps if not p.get('safe_harbour') or p.get('safe_harbour')=='unknown'),'with_reward_table':sum(1 for p in ps if p.get('rewards')),'average_score':round(sum(s['score'] for s in scores)/max(1,len(scores)),2)}
 save('stats.json',stats)
 idx=int(hashlib.sha256(today.encode()).hexdigest(),16)%max(1,len(scores))
 fresh=sorted(vis,key=lambda p:p.get('first_seen_at') or '',reverse=True)[:10]
 picks={'generated_at':today,'daily_pick':scores[idx] if scores else None,'program_of_the_week':scores[int(today.replace('-',''))%max(1,len(scores))] if scores else None,'hall_of_fame':scores[:10],'top_programs':scores[:25],'fresh_finds':[{'company':p.get('company'),'url':p.get('url'),'first_seen_at':p.get('first_seen_at')} for p in fresh],'categories':dict(collections.Counter(p.get('program_type') or 'self-hosted' for p in vis)),'safe_harbour_categories':dict(collections.Counter(p.get('safe_harbour') or 'unknown' for p in vis)),'quality_dashboard':stats}
 save('picks.json',picks)
 for name,snap in [('growth-history.json',stats),('reward-history.json',{'generated_at':today,'with_reward_table':stats['with_reward_table'],'average_score':stats['average_score']})]:
  hist=load(name,[])
  if not hist or hist[-1].get('generated_at')!=today: hist.append(snap)
  save(name,hist)
 save('records.json',[{'company':p.get('company'),'url':p.get('url'),'first_seen_at':p.get('first_seen_at'),'last_checked':p.get('last_checked'),'safe_harbour':p.get('safe_harbour') or 'unknown','scope_status':p.get('scope_status') or 'unknown'} for p in vis])
 save('filters.json',{'generated_at':today,'full_safe_harbour':[p.get('company') for p in vis if p.get('safe_harbour')=='full'],'with_reward_table':[p.get('company') for p in vis if p.get('rewards')],'top_scored':[s['company'] for s in scores[:25]]})
 save('i18n.json',{'en':{'active_programs':'Active programs','paused_programs':'Paused programs','safe_harbour':'Safe harbour','program_score':'Program Score'},'id':{'active_programs':'Program aktif','paused_programs':'Program dijeda','safe_harbour':'Perlindungan aman','program_score':'Skor Program'}})
 save('sync.json',{'generated_at':today,'counts':stats,'readme_badge':f"{len(vis)} visible of {len(ps)} active entries"})
 save('backup.json',{'generated_at':today,'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(DATA.glob('*.json'))}})
 save('health.json',{'generated_at':today,'ok':True,'visible_active':len(vis),'hidden_flagged':len(ps)-len(vis)})
 print(json.dumps(stats,indent=2)); return 0
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('command',choices=['generate','search','top','score','filter']); ap.add_argument('query',nargs='?',default=''); ap.add_argument('--limit',type=int,default=10)
 a=ap.parse_args(); ps=visible(programs())
 if a.command=='generate': return generate()
 if a.command=='search': print(json.dumps([p for p in ps if a.query.lower() in json.dumps(p).lower()][:a.limit],indent=2)); return 0
 scores=sorted((score(p) for p in ps),key=lambda x:-x['score'])
 if a.command=='top': print(json.dumps(scores[:a.limit],indent=2)); return 0
 if a.command=='score': print(json.dumps([s for s in scores if a.query.lower() in (s['company'] or '').lower()],indent=2)); return 0
 print(json.dumps([p.get('company') for p in ps if (p.get('safe_harbour') or 'unknown')==a.query],indent=2)); return 0
if __name__=='__main__': sys.exit(main())
