import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import backend, machine
def test_scope_unknown_stays_unknown(): assert machine.classify_scope('hello')=='unknown'
def test_scope_defined(): assert machine.classify_scope('In scope: example.com')=='defined'
def test_entry_gate_rejects_platform(): assert machine.entry_gate({'company':'Example','url':'https://hackerone.com/example','paid_promise':True})
def test_entry_gate_rejects_swag_only(): assert machine.entry_gate({'company':'Example','url':'https://example.com/bounty','paid_promise':True,'swag_only':True})
def test_score_formula():
 s=backend.score({'company':'Example','url':'https://example.com','rewards':[1,2,3,4,5],'safe_harbour':'full','contact':'security@example.com','status':'active'})
 assert s['score']==100
def test_counts():
 ps=machine.programs(); pa=machine.paused()
 assert ps and pa
 assert all(p.get('status')=='active' for p in ps)
 assert all(p.get('status')=='paused' for p in pa)
