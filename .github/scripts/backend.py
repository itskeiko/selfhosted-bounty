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
 import truth
 return truth.score_program(p)
def generate():
 import truth
 return truth.generate()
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
