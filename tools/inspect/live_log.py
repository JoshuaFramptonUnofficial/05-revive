"""Live log capture for a test session (5 Dec 2026): follow the game's own log/status files while the user plays, stamp every
new line with the wall clock, and pull a window around a reported moment. Read-only on the game's files; it writes
scratch/live-<tag>/live.log only (gitignored). The game's own diagnostics are the "live inspection": pool builds, camera cuts,
hitches, Uber switches, rise/sinkhole lines, lag notes.
Usage (project root):
  tools/venv/Scripts/python.exe -I tools/inspect/live_log.py watch [tag]              # run for the whole session (Ctrl+C)
  tools/venv/Scripts/python.exe -I tools/inspect/live_log.py mark "what the user reported" [tag]
  tools/venv/Scripts/python.exe -I tools/inspect/live_log.py show [--mark N] [--before S] [--after S] [--grep RE] [--max N] [tag]
  tools/venv/Scripts/python.exe -I tools/inspect/live_log.py tail player|teardown|lag|blackframe|audio|probe [--grep RE] [--max N]
  (tag defaults to the newest scratch/live-*/ folder; show defaults: last mark, 120 s before, 20 s after, 60 lines, 230 chars)"""
import os, sys, re, time, glob

USER = os.path.join(os.environ.get('USERPROFILE', '~'), 'AppData', 'LocalLow', 'FlipSwitch Games', 'War of the Worlds')
FILES = {'player': 'Player.log', 'teardown': 'TeardownDiag.txt', 'lag': 'wotw_mp_lag_status.txt', 'blackframe': 'BlackFrameDiag.log',
         'probe': 'wotw_probe_perf_status.txt', 'audio': 'wotw_loading_audio_status.txt', 'cc': 'wotw_cc_status.txt',
         'refusals': 'wotw_tentacle_refusals.txt', 'save': 'wotw_save_restore_status.txt'}

def live_dir(tag):
    if not tag:
        ds = sorted(glob.glob('scratch/live-*'), key=os.path.getmtime)
        tag = os.path.basename(ds[-1])[5:] if ds else 'session'
    d = os.path.join('scratch', 'live-' + tag); os.makedirs(d, exist_ok=True)
    return d

def stamp(): return time.strftime('%H:%M:%S')

def secs(hms):
    h, m, s = hms.split(':'); return int(h) * 3600 + int(m) * 60 + int(s)

def watch(tag):
    d = live_dir(tag); out = open(os.path.join(d, 'live.log'), 'a', encoding='utf8'); pos = {}
    out.write(f'{stamp()} === WATCH START (new lines only; game user folder {USER})\n'); out.flush()
    for k, f in FILES.items():                                   # start at the current end of every file
        p = os.path.join(USER, f); pos[k] = os.path.getsize(p) if os.path.exists(p) else 0
    buf = {}
    while True:
        for k, f in FILES.items():
            p = os.path.join(USER, f)
            if not os.path.exists(p): continue
            n = os.path.getsize(p)
            if n < pos[k]:
                out.write(f'{stamp()} [{k}] === FILE RESET (game restarted or file rewritten)\n'); pos[k] = 0; buf[k] = b''
            if n == pos[k]: continue
            with open(p, 'rb') as fh:
                fh.seek(pos[k]); data = fh.read()
            pos[k] += len(data)
            lines = (buf.get(k, b'') + data).split(b'\n'); buf[k] = lines.pop()
            for ln in lines:
                out.write(f'{stamp()} [{k}] {ln.decode("utf8", "replace").rstrip()}\n')
            out.flush()
        time.sleep(0.5)

def mark(tag, text):
    p = os.path.join(live_dir(tag), 'live.log'); n = 1 + sum(1 for l in open(p, encoding='utf8') if '=== MARK #' in l) if os.path.exists(p) else 1
    with open(p, 'a', encoding='utf8') as f: f.write(f'{stamp()} === MARK #{n}: {text}\n')
    print(f'mark #{n} at {stamp()}')

def tail(alias, grep, mx):
    p = os.path.join(USER, FILES[alias]); data = open(p, 'rb').read()[-400000:].decode('utf8', 'replace').splitlines()
    rx = re.compile(grep, re.I) if grep else None
    rows = [l for l in data if (rx.search(l) if rx else True)][-mx:]
    for l in rows: print(l[:230])

def show(tag, markno, before, after, grep, mx):
    p = os.path.join(live_dir(tag), 'live.log'); L = open(p, encoding='utf8').read().splitlines()
    marks = [i for i, l in enumerate(L) if '=== MARK #' in l]
    if not marks: sys.exit('no marks in ' + p)
    i = marks[-markno] if markno <= len(marks) else marks[0]; t0 = secs(L[i][:8]); print(L[i])
    rx = re.compile(grep, re.I) if grep else None; rows = []
    for j in range(max(0, i - 4000), min(len(L), i + 4000)):
        if j == i: continue
        l = L[j]
        try: dt = secs(l[:8]) - t0
        except ValueError: continue
        if dt < -86400 / 2: dt += 86400                           # past midnight
        if -before <= dt <= after and (rx.search(l) if rx else True): rows.append((dt, l))
    for dt, l in rows[-mx:]: print(f'{dt:+6.0f}s {l[:230]}')
    print(f'({len(rows)} lines in the window)')

if __name__ == '__main__':
    a = sys.argv[1:]; cmd = a[0] if a else 'show'; pos = []; opt = {}; i = 1
    while i < len(a):                                            # --key=value or --key value; everything else is positional
        if a[i].startswith('--'):
            k, _, v = a[i][2:].partition('=')
            if not v and i + 1 < len(a) and not a[i + 1].startswith('--'): v = a[i + 1]; i += 1
            opt[k] = v
        else: pos.append(a[i])
        i += 1
    def num(k, d): return float(opt[k]) if k in opt else d
    if cmd == 'watch': watch(pos[0] if pos else None)
    elif cmd == 'mark': mark(pos[1] if len(pos) > 1 else None, pos[0])
    elif cmd == 'tail': tail(pos[0], opt.get('grep'), int(num('max', 40)))
    elif cmd == 'show': show(pos[0] if pos else None, int(num('mark', 1)), num('before', 120), num('after', 20), opt.get('grep'), int(num('max', 60)))
    else: sys.exit(__doc__)
