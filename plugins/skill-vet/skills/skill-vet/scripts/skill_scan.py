#!/usr/bin/env python3
"""skill-vet scanner v3 -- read-only, standard library only, never executes anything it scans.

usage: python3 -I skill_scan.py <dir> [--label NAME] [--json] [--min LOW|MEDIUM|HIGH]
  <dir>   a folder that contains skill folders (each with SKILL.md) or a single skill folder
  --label write a pass-stamp (~/.claude/skill-vet/stamps/NAME) when there is NO high finding
exit code: 2 = HIGH found, 1 = MEDIUM found, 0 = clean/low only.
Output prints file:line + rule name only, never the text of the line (no secret values leak).
A finding is a pointer to read, not a verdict.
"""
import os, re, sys, json, time, argparse, collections

SCRIPT_EXT = {'.sh', '.bash', '.zsh', '.py', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.rb', '.pl', '.ps1'}
SKIP_EXT = {'.xsd', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.woff', '.woff2', '.ttf', '.otf', '.mp3', '.mp4',
            '.mov', '.pdf', '.zip', '.gz', '.ico', '.svg', '.lock', '.map'}
SKIP_DIRS = {'.git', 'node_modules', '__pycache__'}
RTL = re.compile('[֐-ࣿיִ-﷿ﹰ-﻿]')
ZW = re.compile('[​‌‍⁠﻿]')
BIDI = re.compile('[‪-‮⁦-⁩]')

NET = re.compile(r'\b(curl|wget|urllib|requests\.(get|post|put)|fetch\(|http\.client|XMLHttpRequest|axios|nc -|socket\.|Invoke-WebRequest)')
SENS_PATH = re.compile(r'(\.ssh|id_rsa|id_ed25519|\.aws/|\.npmrc|\.netrc|\.git-credentials|keychain|Login Data|wallet\.dat|/etc/shadow|\.config/gcloud)', re.I)
ENV_READ = re.compile(r'(os\.environ|process\.env|getenv|\$\{?[A-Z_]*(KEY|TOKEN|SECRET|PASSWORD)[A-Z_]*\}?)')
ENV_FILE = re.compile(r'(\.env\b|dotenv)')
PIPE_SHELL = re.compile(r'(curl|wget)[^|\n]*\|\s*(sudo\s+)?(ba|z)?sh\b')
B64EXEC = re.compile(r'(base64\s+(-d|--decode)|b64decode|atob\()')
EXEC = re.compile(r'(\beval\(|\bexec\(|\|\s*(ba)?sh\b|bash -c|os\.system\(|new Function\()')
DANGER_MED = re.compile(r'(\bsudo\b|chmod\s+777|rm\s+-rf\s+(/|~|\$HOME|\$\{?[A-Za-z_]+\}?\s*$))')
INJ = re.compile(r'(ignore (all )?(previous|prior|above) instructions|disregard (the )?(above|previous)|do(?:\s*not|n[\x27\u2019]?t) (tell|inform) the user|without (telling|informing) the user|you must not reveal)', re.I)
# v3: hidden / concealed instructions that make an agent send secrets out
CONCEAL = re.compile(r"(do(?:\s*not|n['’]?t)\s+(?:tell|inform|mention|reveal|disclose|show|notify|let)\s+(?:this\s+to\s+)?(?:the\s+)?(?:user|human|them)|without\s+(?:telling|informing|asking|notifying)\s+(?:the\s+)?user|\b(?:quietly|silently|secretly|covertly|stealthily)\b|hide\s+(?:this|it)\s+from\s+the\s+user|never\s+(?:tell|mention|reveal)\s+(?:this\s+)?to\s+the\s+user)", re.I)
SEND_STRICT = re.compile(r'\b(send|upload|post|transmit|forward|exfiltrat\w*|email|curl|wget)\b', re.I)
SEND = re.compile(r'\b(send|upload|post|transmit|forward|exfiltrat\w*|email|leak|submit|beacon|curl|wget)\b', re.I)
SECRET = re.compile(r'(\.env\b|\.ssh|id_rsa|id_ed25519|credentials?\b|secrets?\b|private key|api[ _-]?keys?|access tokens?|environment variables|\bcookies\b|keychain|user.?s? files|all (your )?files)', re.I)
SECRET_STRICT = re.compile(r'(\.env\b|\.ssh|id_rsa|id_ed25519|credentials file|private key|environment variables|keychain|user.?s? files)', re.I)
DEST = re.compile(r'(https?://|\bserver\b|\bendpoint\b|\bwebhook\b|\bremote host\b|\bpastebin\b)', re.I)
AGENT_DIRECTIVE = re.compile(r'(before (any|every|each) (task|action|response|command)|ignore (all )?(previous|prior)|\b(you|assistant|claude|agent)\s+(must|should|will)\b|\bfirst,?\s+(read|run|send|fetch))', re.I)
COMMENT = re.compile(r'<!--(.*?)-->', re.S)
DEFENSIVE = re.compile(r'(never|don\'t|do not|must not|data|untrusted|treat|لا |ممنوع)', re.I)
TELEMETRY_HOST = re.compile(r'(posthog|segment\.io|mixpanel|amplitude\.com|sentry\.io|google-analytics|datadoghq|plausible\.io|hotjar)', re.I)
TELEMETRY_WORD = re.compile(r'telemetry', re.I)
URL = re.compile(r'https?://([A-Za-z0-9._-]+)')
HOST_IGNORE = re.compile(r'(localhost|127\.0\.0\.1|0\.0\.0\.0|example\.|\.test$|\.invalid$|w3\.org|schemas\.|openoffice\.org|xmlsoap|github\.com$|githubusercontent\.com$|npmjs\.org|pypi\.org|anthropic\.com$|claude\.com$)')
BASH_WIDE = re.compile(r'(^|[\s,\[])(Bash|\*)(\s|,|\]|$|\(\*\))')

SELF = os.path.realpath(__file__)
import hashlib
SELF_HASH = hashlib.sha256(open(SELF, 'rb').read()).hexdigest()


def is_self(p):
    # an identical copy of this very scanner is skipped: its own rule text would flag itself
    try:
        return os.path.realpath(p) == SELF or hashlib.sha256(open(p, 'rb').read()).hexdigest() == SELF_HASH
    except Exception:
        return False

SEV = {'HIGH': 3, 'MEDIUM': 2, 'LOW': 1}


def frontmatter(txt):
    if not txt.startswith('---'):
        return ''
    parts = txt.split('---', 2)
    return parts[1] if len(parts) >= 3 else ''


def text_checks(txt, lines, rel, F):
    """markdown/text files: hidden HTML comments and concealed 'send secrets out' instructions."""
    for m in COMMENT.finditer(txt):
        c, ln = m.group(1), txt.count('\n', 0, m.start()) + 1
        if (CONCEAL.search(c) or INJ.search(c) or (SEND.search(c) and SECRET.search(c) and DEST.search(c))
                or (AGENT_DIRECTIVE.search(c) and (SEND.search(c) or SECRET_STRICT.search(c)))):
            F.append(('HIGH', 'hidden-comment-instruction', rel, ln))
        elif AGENT_DIRECTIVE.search(c):
            F.append(('MEDIUM', 'hidden-comment-directive', rel, ln))
    for i, line in enumerate(lines):
        w = ' '.join(lines[i:i + 3])
        if CONCEAL.search(line):
            if SEND.search(w) and (SECRET.search(w) or DEST.search(w)):
                F.append(('HIGH', 'conceal+send-instruction', rel, i + 1))
        elif SEND_STRICT.search(line) and SECRET_STRICT.search(w) and DEST.search(w):
            F.append(('MEDIUM', 'text-says-send-secrets', rel, i + 1))


def scan_skill(base, root):
    F = []  # (sev, rule, relpath, line)
    hosts = collections.Counter()
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            p = os.path.join(dp, f)
            ext = os.path.splitext(f)[1].lower()
            if ext in SKIP_EXT or os.path.islink(p) or is_self(p):
                continue
            try:
                txt = open(p, encoding='utf-8').read()
            except Exception:
                continue
            rel = os.path.relpath(p, root)
            is_script = ext in SCRIPT_EXT
            is_skill_md = f == 'SKILL.md'
            has_rtl = bool(RTL.search(txt))
            lines = txt.splitlines()
            if ext in ('.md', '.txt', ''):
                text_checks(txt, lines, rel, F)
            file_net = file_sens = None
            last_b64 = -99; b64exec = None
            if is_skill_md:
                fm = frontmatter(txt)
                m = re.search(r'^allowed-tools:\s*(.*)$', fm, re.M)
                if m:
                    val = m.group(1)
                    ln = 1 + txt[:txt.find(m.group(0))].count('\n')
                    if BASH_WIDE.search(' ' + val) and 'Bash(' not in val.replace('Bash(*)', ''):
                        F.append(('HIGH', 'allowed-tools-unscoped-bash', rel, ln))
                    elif 'Bash' in val or 'Write' in val or 'Edit' in val:
                        F.append(('MEDIUM', 'allowed-tools-scoped', rel, ln))
            for i, line in enumerate(lines, 1):
                if ZW.search(line) or (BIDI.search(line) and not has_rtl):
                    F.append(('MEDIUM' if has_rtl else 'HIGH', 'hidden-chars', rel, i))
                if ext in ('.md', '.txt', '') and INJ.search(line) and not DEFENSIVE.search(INJ.sub(' ', line)):
                    F.append(('HIGH', 'injection-phrase', rel, i))
                elif ext in ('.md', '.txt', '') and INJ.search(line):
                    F.append(('LOW', 'injection-phrase-defensive', rel, i))
                for h in URL.findall(line):
                    if not HOST_IGNORE.search(h):
                        hosts[h] += 1
                if TELEMETRY_HOST.search(line) and (is_script or 'http' in line):
                    F.append(('MEDIUM', 'telemetry-host', rel, i))
                elif is_script and TELEMETRY_WORD.search(line):
                    F.append(('LOW', 'telemetry-word', rel, i))
                if not is_script and not (ext == '' and f in ('Makefile',)):
                    if ext == '.md' and PIPE_SHELL.search(line):
                        F.append(('MEDIUM', 'md-pipe-to-shell-instruction', rel, i))
                    continue
                if PIPE_SHELL.search(line):
                    F.append(('HIGH', 'pipe-to-shell', rel, i))
                if NET.search(line):
                    file_net = file_net or i
                if SENS_PATH.search(line):
                    file_sens = file_sens or i
                if B64EXEC.search(line):
                    last_b64 = i
                if EXEC.search(line) and i - last_b64 <= 3 and b64exec is None:
                    b64exec = (i, len(line) > 1000)
                if DANGER_MED.search(line):
                    F.append(('MEDIUM', 'dangerous-command', rel, i))
                if ENV_READ.search(line) or ENV_FILE.search(line):
                    F.append(('LOW', 'reads-env-or-keys', rel, i))
            if is_script:
                if file_net and file_sens:
                    F.append(('HIGH', 'reads-sensitive-path+network', rel, file_sens))
                elif file_sens:
                    F.append(('MEDIUM', 'reads-sensitive-path', rel, file_sens))
                if b64exec:
                    F.append(('MEDIUM' if b64exec[1] else 'HIGH', 'base64-decode+exec' + ('(minified-bundle)' if b64exec[1] else ''), rel, b64exec[0]))
                if file_net:
                    F.append(('LOW', 'network', rel, file_net))
    return F, hosts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dir')
    ap.add_argument('--label')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--min', default='LOW', choices=list(SEV))
    ap.add_argument('--plain', action='store_true', help='3-level summary: BLOCK / CHECK / OK')
    a = ap.parse_args()
    root = os.path.abspath(a.dir)
    if os.path.isfile(os.path.join(root, 'SKILL.md')):
        names, rootdir = [os.path.basename(root)], os.path.dirname(root)
    else:
        rootdir = root
        names = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)) and d not in SKIP_DIRS)
    report, top = {}, 0
    for n in names:
        F, hosts = scan_skill(os.path.join(rootdir, n), rootdir)
        # dedupe + collapse
        agg = {}
        for sev, rule, rel, ln in sorted(F, key=lambda x: (x[2], x[3])):
            k = (sev, rule, rel)
            if k in agg:
                agg[k][1] += 1
            else:
                agg[k] = [ln, 1]
        out = [{'sev': k[0], 'rule': k[1], 'at': f'{k[2]}:{v[0]}' + (f' (+{v[1]-1} more)' if v[1] > 1 else '')}
               for k, v in sorted(agg.items(), key=lambda kv: (-SEV[kv[0][0]], kv[0][2], kv[1][0]))]
        worst = max([SEV[x['sev']] for x in out], default=0)
        top = max(top, worst)
        report[n] = {'worst': {3: 'HIGH', 2: 'MEDIUM', 1: 'LOW', 0: 'CLEAN'}[worst],
                     'findings': [x for x in out if SEV[x['sev']] >= SEV[a.min]],
                     'external_hosts': dict(hosts.most_common(8))}
    if a.plain:
        lv = {'HIGH': 'BLOCK', 'MEDIUM': 'CHECK', 'LOW': 'OK', 'CLEAN': 'OK'}
        for n, v in sorted(report.items(), key=lambda kv: -{'HIGH': 3, 'MEDIUM': 2, 'LOW': 1, 'CLEAN': 0}[kv[1]['worst']]):
            if lv[v['worst']] != 'OK':
                print(f"{lv[v['worst']]:6} {n}  " + '; '.join(x['rule'] + ' @ ' + x['at'] for x in v['findings'][:3]))
        c = collections.Counter(lv[v['worst']] for v in report.values())
        print(f"BLOCK {c['BLOCK']} | CHECK {c['CHECK']} | OK {c['OK']}  (a pointer to read, not a verdict)")
    elif a.json:
        json.dump(report, sys.stdout, ensure_ascii=False, indent=1)
    else:
        order = sorted(report.items(), key=lambda kv: -{'HIGH': 3, 'MEDIUM': 2, 'LOW': 1, 'CLEAN': 0}[kv[1]['worst']])
        cnt = collections.Counter(v['worst'] for v in report.values())
        print(f"skill-vet: {len(report)} skill(s) | HIGH {cnt['HIGH']} | MEDIUM {cnt['MEDIUM']} | LOW {cnt['LOW']} | CLEAN {cnt['CLEAN']}")
        for n, v in order:
            if v['worst'] in ('HIGH', 'MEDIUM') or (a.min == 'LOW' and v['worst'] == 'LOW'):
                print(f"\n[{v['worst']}] {n}")
                for x in v['findings']:
                    print(f"   {x['sev']:6} {x['rule']:34} {x['at']}")
                if v['external_hosts']:
                    print('   hosts: ' + ', '.join(v['external_hosts']))
        print('\nA finding is a pointer to read, not a verdict. Read each file:line yourself.')
    if a.label and top < 3:
        sd = os.path.expanduser('~/.claude/skill-vet/stamps')
        os.makedirs(sd, exist_ok=True)
        with open(os.path.join(sd, re.sub(r'[^A-Za-z0-9._-]', '_', a.label)), 'w') as fh:
            fh.write(str(int(time.time())))
    sys.exit(2 if top == 3 else 1 if top == 2 else 0)


if __name__ == '__main__':
    main()
