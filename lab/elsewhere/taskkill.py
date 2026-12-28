"""taskkill /T /F /PID n: ends a program and everything it started."""
import sys
import psutil

words = [x.upper() for x in sys.argv[1:]]; pids = [int(words[n + 1]) for n, x in enumerate(words) if x == "/PID"]
if not pids or set(words) - {"/T", "/F", "/PID", *map(str, pids)}: import windows; sys.exit(str(windows.needs("taskkill " + " ".join(sys.argv[1:]))))
code = 0
for pid in pids:
    try: top = psutil.Process(pid); every = (top.children(recursive=True) if "/T" in words else []) + [top]
    except psutil.NoSuchProcess: print(f'ERROR: The process "{pid}" not found.', file=sys.stderr); code = 128; continue
    for p in every:
        try: p.kill()
        except psutil.NoSuchProcess: pass
    print(f"SUCCESS: The process with PID {pid} has been terminated.")
sys.exit(code)
