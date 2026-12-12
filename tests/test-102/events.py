"""Test #102 trigger extraction + feasibility gate (spec: ../test-102-delta-risk-analyst-registration.md).
Grade downgrade A/A+ -> B/C from h3 grade_actions_daily.json (PIT panel, 1,053 sessions).
#72 risk-off flips: daily regime series not stored in results json -> TODO hook marked below;
grade-only count is the conservative gate number."""
import json, collections, pathlib
BASE=pathlib.Path(__file__).resolve().parent.parent

def load_panel():
    return json.load(open(BASE/'h3-paper-trading/grade_actions_daily.json'))

def downgrade_events(start='2023-06-01'):
    d=load_panel(); ev=[]
    for name,rows in d['actions'].items():
        for prev,cur in zip(rows,rows[1:]):
            if cur['date']>=start and prev['grade'] in ('A','A+') and cur['grade'] in ('B','C'):
                ev.append(dict(date=cur['date'],name=name,from_grade=prev['grade'],
                               to_grade=cur['grade'],close=cur.get('close_adj')))
    return sorted(ev,key=lambda e:(e['date'],e['name']))

def riskoff_events():
    # TODO once #72 daily regime/basket series is exported: flips to risk-off for basket names.
    # Not in subsector-rotation-test-72 results json (aggregates only). Returns [] until wired;
    # gate below therefore understates total triggers (conservative).
    return []

if __name__=='__main__':
    for start in ['2023-06-01','2023-12-01','2024-06-01']:
        ev=downgrade_events(start); names=set(e['name'] for e in ev)
        print(f"from {start}: {len(ev)} downgrade events, {len(names)} names, "
              f"gate(>=100 ev,>=15 names)={'PASS' if len(ev)>=100 and len(names)>=15 else 'FAIL'}")
        print('  top:',collections.Counter(e['name'] for e in ev).most_common(5))
    ev=downgrade_events()
    json.dump(ev,open(pathlib.Path(__file__).parent/'events.json','w'),indent=1)
    print('wrote events.json',len(ev))
