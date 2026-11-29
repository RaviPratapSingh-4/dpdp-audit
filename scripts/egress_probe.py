"""Run inside the api container: Get-Content scripts\\egress_probe.py -Raw | docker compose exec -T api python -"""
import errno
import socket
import sys

OPEN, BLOCKED = "reachable", "blocked"


def probe(host, port):
    s = socket.socket()
    s.settimeout(3)
    try:
        s.connect((host, port))
        return OPEN
    except ConnectionRefusedError:
        return OPEN  # host answered, nothing listening: not filtered
    except socket.timeout:
        return BLOCKED
    except OSError as e:
        return BLOCKED if e.errno in (errno.EHOSTUNREACH, errno.ENETUNREACH, errno.EACCES) else f"error {e.errno}"
    finally:
        s.close()


def status(path):
    out = {}
    for line in open(path):
        k, _, v = line.partition(":")
        out[k] = v.strip()
    return out


checks = [
    ("database (db:5432)", "172.28.0.5", 5432, OPEN),
    ("demo store", "172.28.0.10", 8001, OPEN),
    ("docker gateway / host", "172.28.0.1", 80, BLOCKED),
    ("cloud metadata", "169.254.169.254", 80, BLOCKED),
    ("private 10.0.0.1", "10.0.0.1", 80, BLOCKED),
    ("private 192.168.1.1", "192.168.1.1", 80, BLOCKED),
    ("public internet (1.1.1.1:443)", "1.1.1.1", 443, OPEN),
]
failed = 0
for label, host, port, want in checks:
    got = probe(host, port)
    ok = got == want
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {label}: {got} (expected {want})")

try:
    ok = socket.gethostbyname("db") == "172.28.0.5"
except OSError:
    ok = False
failed += not ok
print(f"{'PASS' if ok else 'FAIL'}  DNS: db resolves to 172.28.0.5")

st = status("/proc/1/status")
ok = st["Uid"].split()[0] == "10001" and set(st["CapEff"]) == {"0"}
failed += not ok
print(f"{'PASS' if ok else 'FAIL'}  main process: Uid {st['Uid'].split()[0]}, CapEff {st['CapEff']} (expected 10001, all zero)")
sys.exit(1 if failed else 0)
