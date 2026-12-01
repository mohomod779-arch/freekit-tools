#!/usr/bin/env python3
"""skill-vet session audit (SessionStart). Standard library only, never deletes or disables anything.
1) if the last background audit found HIGH findings in your installed skills, tell Claude to warn you (plain words).
2) if the last audit is older than 24 h, start a new one in the background (no delay at session start).
Turn off: create the file ~/.claude/skill-vet/off
"""
import sys, os, json, time, subprocess

home = os.path.expanduser('~')
state = os.path.join(home, '.claude', 'skill-vet')
result = os.path.join(state, 'last_audit.json')
SCAN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skills', 'skill-vet', 'scripts', 'skill_scan.py')
TARGET = os.path.join(home, '.claude', 'skills')

if '--worker' in sys.argv:
    try:
        r = subprocess.run([sys.executable, '-I', SCAN, TARGET, '--json', '--min', 'HIGH'], capture_output=True, text=True, timeout=600)
        rep = json.loads(r.stdout)
        high = [{'name': n, 'rules': sorted({f['rule'] for f in v['findings']})} for n, v in rep.items() if v['worst'] == 'HIGH']
        os.makedirs(state, exist_ok=True)
        tmp = result + '.tmp'
        json.dump({'ts': int(time.time()), 'scanned': len(rep), 'high': high}, open(tmp, 'w'))
        os.replace(tmp, result)
    except Exception:
        pass
    sys.exit(0)

if os.path.exists(os.path.join(state, 'off')) or not os.path.isdir(TARGET):
    sys.exit(0)
last = {}
try:
    last = json.load(open(result))
except Exception:
    pass
if not last or time.time() - last.get('ts', 0) > 86400:
    subprocess.Popen([sys.executable, '-I', os.path.abspath(__file__), '--worker'], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if last.get('high'):
    names = ', '.join(h['name'] for h in last['high'][:8])
    msg = (f"skill-vet: the last audit of your installed skills found HIGH findings in {len(last['high'])} of {last.get('scanned', '?')}: {names}. "
           "Tell the user once, in plain words, and open the reported file:line yourself "
           f"(python3 -I {SCAN} {TARGET}/<name> --min HIGH). A finding is a pointer, not a verdict. "
           "Do NOT delete or disable anything without asking.")
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': msg}}))
