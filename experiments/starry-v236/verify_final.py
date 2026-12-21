"""Check the published v236 source, dispatch tickets and reviewed results offline."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACK = HERE / 'final_exp'
ARCHIVE = PACK / '05_证据归档'
RUNS = ARCHIVE / 'formal-241'


def require(condition, subject):
    if not condition:
        raise ValueError('v236 final verification failed: ' + str(subject))


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest = HERE / 'FINAL_SHA256SUMS'
    entries = set()
    for line in manifest.read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ', 1)
        path = ROOT / name
        require(HERE in path.resolve().parents and not path.is_symlink(), name)
        require(name not in entries and digest(path) == expected, name)
        entries.add(name)
    print('Release file checksums:', len(entries), flush=True)
    for script in (HERE / 'verify.py', PACK / '核验资料.py'):
        subprocess.run([sys.executable, '-B', str(script)], cwd=str(ROOT), check=True)

    verified = load(RUNS / 'final-verification' / 'checked.json')
    status = load(ARCHIVE / '正式状态.json')
    coverage = load(RUNS / 'coverage.json')
    require(verified['verified'] and status['phase'] == 'complete_reviewed', 'final status')
    expected = dict(directories=267, reviewed=705, passed=649, failed=56, remaining=0)
    require(verified['counts'] == expected, 'recorded totals')
    for k, value in expected.items():
        require(status[k] == coverage[k] == value, k)
    for name, value in verified['artifacts'].items():
        require(digest(RUNS / name) == value, name)
    for name, value in verified['raw_snapshots'].items():
        root = ARCHIVE if name == '已锁版.json' else RUNS
        require(digest(root / name) == value, name)
    for name in ('已锁版.json', 'formal-241/matrix.json'):
        require(digest(ARCHIVE / name) == digest(HERE / name), name)

    matrix = load(RUNS / 'matrix.json')
    for k in ('kernel', 'resources'):
        require(matrix[k] == verified[k], k)
    reviews = load(RUNS / 'failure-review.json')
    with (RUNS / '执行记录与日志索引.csv').open(encoding='utf-8-sig', newline='') as fp:
        index = list(csv.DictReader(fp))
    require(len(index) == len(matrix['slots']) == 267 and len(reviews) == 46, 'slots')
    totals = Counter()
    scripts, dispatches, logs = set(), set(), set()
    for spec, row in zip(matrix['slots'], index):
        slot = spec['id']
        receipt = load(RUNS / 'accepted' / (slot + '.json'))
        uid = receipt['dispatch']
        ticket = load(RUNS / 'tickets' / (uid + '.json'))
        require(slot == row['试次标识'] == receipt['slot'] == ticket['slot'], slot)
        require(uid == ticket['id'] == row['执行批号'] and uid not in dispatches, slot)
        require(row['回执文件'] == 'accepted/' + slot + '.json', slot)
        require(row['调度记录'] == 'tickets/' + uid + '.json', uid)
        require(ticket['seal'] == receipt['seal'] and ticket['created'] == row['启动时间'], uid)
        dispatches.add(uid)
        script = Path(ticket['runner']).name
        require(script == row['执行脚本'], slot)
        require(digest(HERE / 'formal-241' / script) == ticket['runner_sha'], script)
        scripts.add(script)
        results = receipt['results']
        require(sorted(r[:2] for r in results) == sorted(r[:2] for r in spec['refs']), slot)
        bad = sum(not r[2] for r in results)
        require([len(results), len(results)-bad, bad] == [int(row[k]) for k in ('判定数','通过','未通过')], slot)
        require((bad > 0) == (slot in reviews), slot)
        if bad:
            data = json.dumps(receipt, sort_keys=True, separators=(',', ':')).encode()
            require(hashlib.sha256(data).hexdigest() == reviews[slot]['receipt'], slot)
        totals.update(bool(r[2]) for r in results)
        names = row['非空日志文件名（相对 logs，多个用 | 隔开）']
        files = names.split(' | ') if names else []
        require(len(files) == int(row['日志数']), slot)
        for name in files:
            require(name.startswith(uid) and Path(name).name == name and name not in logs, name)
            require((RUNS / 'logs' / name).stat().st_size > 0, name)
            logs.add(name)
    require(totals == Counter({True: 649, False: 56}), totals)
    require(len(logs) == 74 and len(scripts) == 16, 'log and runner counts')
    print('Final v236 verified: 267 dispatches, 16 runners, 74 logs, 46 failure reviews, 705 decisions.')


if __name__ == '__main__':
    main()
