#!/usr/bin/env python3
"""skill-vet guard (PreToolUse, matcher=Bash). ~60 lines, standard library, read-only except it reads stamp files.

Blocks (exit 2) a Bash command that INSTALLS a skill/plugin into Claude until a scan stamp exists for it.
Best-effort, NOT a security boundary (Claude Code docs say hooks matching on command text are best-effort).
Turn off: create the file ~/.claude/skill-vet/off
"""
import sys, os, re, json, time

home = os.path.expanduser('~')
if os.path.exists(os.path.join(home, '.claude', 'skill-vet', 'off')):
    sys.exit(0)
try:
    cmd = json.load(sys.stdin).get('tool_input', {}).get('command', '') or ''
except Exception:
    sys.exit(0)

SKILL_DIR = r'(\.claude/(skills|plugins)|\.agents/skills|/\.claude/commands)'
INSTALL = [
    r'\bnpx\s+(-y\s+)?[@\w./-]*skills?[\w./-]*\s+(add|install)\b',
    r'\bclaude\s+plugin\s+(install|marketplace\s+add)\b',
    r'(^|\s)/plugin\s+(install|marketplace\s+add)\b',
    r'\bgit\s+clone\b[^;&|\n]*' + SKILL_DIR,
    r'\b(cp|mv|rsync|ln|unzip|tar)\b[^;&|\n]*' + SKILL_DIR,
    r'\b(curl|wget)\b[^;&|\n]*(-o|-O|--output)[^;&|\n]*' + SKILL_DIR,
    r'\bgit\s+submodule\s+add\b[^;&|\n]*' + SKILL_DIR,
]
hit = [i for i, p in enumerate(INSTALL) if re.search(p, cmd)]
if not hit:
    sys.exit(0)
if 'skill-vet' in cmd and set(hit) <= {1, 2}:   # only the plugin install/update of this tool itself
    sys.exit(0)

# labels the command may refer to: repo names, plugin names (before @), last path parts
labels = set()
for t in re.split(r'\s+', cmd):
    t = t.strip('\'"')
    base = re.sub(r'\.git$', '', t.rstrip('/').split('/')[-1]).split('@')[0]
    if base and not base.startswith('-'):
        labels.add(re.sub(r'[^A-Za-z0-9._-]', '_', base))
stamps = os.path.join(home, '.claude', 'skill-vet', 'stamps')
for l in labels:
    f = os.path.join(stamps, l)
    if os.path.exists(f) and time.time() - os.path.getmtime(f) < 86400:
        sys.exit(0)

root = os.environ.get('CLAUDE_PLUGIN_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
scan = os.path.join(root, 'skills', 'skill-vet', 'scripts', 'skill_scan.py')
sys.stderr.write(
    "skill-vet: blocked. This command installs a skill/plugin that was not scanned yet.\n"
    "1) fetch the source into a NEW empty folder OUTSIDE ~/.claude (clone only, never run anything from it)\n"
    f"2) python3 -I {scan} <that-folder> --label <name-used-in-the-install-command>\n"
    "3) read every HIGH/MEDIUM file:line yourself and tell the user in plain words what you found\n"
    "4) only if there is no HIGH and the user agrees, run the original command again (the scan stamp is valid 24 h)\n"
)
sys.exit(2)
