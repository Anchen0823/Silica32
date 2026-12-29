"""Cross-check the browser game against the NAND/FF model, without Minecraft.

Run from the source directory with python -B check_crystal.py. Requires Node.
The first-clear trace contains only physical controls, one entry per clock.
"""
from collections import Counter
import json
from pathlib import Path
from random import Random
import subprocess

from crystal import Game, W, H, KEYS


BRIDGE = """
const {api} = require('./qa/shards-check.cjs')();
const {keys,fixtures} = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const live = [api.reset()];
for(const k of keys) live.push(k === 'reset' ? api.reset() : api.step(k));
const scans = fixtures.map(s => {
    const trace = [];
    for(const k of ['left','turn','right']) {
        s = api.transition(s,k);
        trace.push(s);
    }
    return trace;
});
process.stdout.write(JSON.stringify({live,scans}));
"""


def compare(g, web, label):
    actual = g.state()
    # Only the low four bits of the browser's lifetime count are on the board.
    assert web["score"] == web["total"] % 16, (label, web)
    assert actual == {k:v for k,v in web.items() if k != "total"}, (label, actual, web)
    for axis, width, start in (("x", W-1, 2), ("y", H-1, 6)):
        bits = [g.q[f"r{axis}{i}"] ^ (i == start) for i in range(width)]
        assert sum(bits) == 1, (label, axis, bits)
    assert not (g.q["over"] and g.q["settle"]), label
    return actual


def setup_scan(g, s):
    # Inject a post-lock test vector into the *model* only. The reachable
    # first-clear run starts at physical reset and never uses this helper.
    g.q = dict.fromkeys(g.q, 0)
    g.q["settle"] = 1
    g.q["kind"] = s["kind"]
    for i in range(4):
        g.q[f"rp{i}"] = ((s["p"] ^ 7) >> i) & 1
        g.q[f"score{i}"] = (s["score"] >> i) & 1
    for y,row in enumerate(s["rows"]):
        for x in range(W):
            g.q[f"b{y}_{x}"] = (row >> x) & 1


def main():
    first = (["turn","left","left"] + ["down"]*16
             + ["turn","right","right"] + ["down"]*15)
    rng = Random(5106)
    keys = first + ["down","reset"] + ["down"]*32 + ["left","turn","right","reset"]
    for _ in range(48):
        keys.extend(rng.choice(["turn","left","right"] + ["down"]*5) for _ in range(43))
        keys.append("reset")
    # Every subset of completed rows, with both pending shapes. Include
    # overflow 15 -> 0 and two consecutive removals in a single SCAN phase.
    fixtures = [
        dict(x=2,y=6,p=p,kind=kind,phase="settle",score=15,total=15,
             rows=[63 if mask >> i & 1 else i+1 for i in range(H)])
        for kind,p in enumerate((7,9)) for mask in range(1 << H)
    ]
    result = subprocess.run(
        ["node","-e",BRIDGE], input=json.dumps(dict(keys=keys,fixtures=fixtures)),
        text=True, encoding="utf-8", stdout=subprocess.PIPE, check=True)
    web = json.loads(result.stdout)
    g = Game()
    initial = compare(g, web["live"][0], "reset")
    phases = Counter()
    first_state = None
    assert len(web["live"]) == len(keys)+1
    for i,k in enumerate(keys,1):
        assert k in KEYS
        g.step(k)
        s = compare(g, web["live"][i], ("play",i,k))
        phases[s["phase"]] += 1
        if k == "reset":
            assert s == initial and not any(g.q.values())
        if i < len(first):
            assert s["score"] == 0
        if i == len(first):
            assert s["score"] == 1 and s["phase"] == "settle"
            assert s["rows"] == [21,8,0,0,0,0,0,0]
            first_state = s
    assert all(phases[k] for k in ("play","settle","over"))
    assert len(web["scans"]) == len(fixtures)
    wraps = doubles = 0
    for i,(fixture,trace) in enumerate(zip(fixtures,web["scans"])):
        setup_scan(g,fixture)
        compare(g,fixture,("seed",i))
        assert len(trace) == 3
        for k,expected in zip(("left","turn","right"),trace):
            g.step(k)
            compare(g,expected,("scan",i,k))
        wraps += trace[0]["score"] == 0
        doubles += trace[1]["score"] == 1
    assert (wraps,doubles) == (510,494)
    stats = dict(live_steps=len(keys),phases=dict(phases),resets=keys.count("reset"),
                 scan_vectors=len(fixtures),scan_steps=len(fixtures)*3,
                 score_wraps=wraps,consecutive_clears=doubles)
    report = dict(keys=first,state=first_state,stats=stats)
    Path("qa/firstclear.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("PASS browser vs gates", stats)
    print("First clear", len(first), first_state)


if __name__ == "__main__":
    main()
