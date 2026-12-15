"""Replay every opening-subject review through the first acceptance."""

import argparse
import json
import struct
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from hashlib import sha256

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1

from .original import machine
from .review import Proposal, paired, retry, review, reviewed_line
from .short_subject import attempts
from .subject_sweep import combine, fingerprint
from .verify_subject import image
from .verify_voicing import GRID, STRIDE, signed, words


def verify(seed, show=False):
    independent = list(attempts(seed))
    m = machine(image(), seed, 2)

    def read(a, count=1):
        return words(m.mem_read(a, 4 * count), 0, count)

    def row(a, count):
        return struct.unpack(f"{count}b", m.mem_read(a, count))

    proposals = []
    penalties = []
    expected = True

    def check(label, x, y):
        if x != y:
            raise AssertionError((seed, len(proposals), label, x, y))

    def trace(m, pc, size, _):
        nonlocal expected, base
        if pc == 0x132BC:
            check("new attempt", expected, True)
            v, t = m.reg_read(UC_ARM_REG_R0), m.reg_read(UC_ARM_REG_R1)
            key, kind, n, width, period = read(0x52470, 5)
            check("opening", t, 0)
            base = GRID + STRIDE * v
            p = Proposal(
                t,
                width,
                period,
                kind,
                key,
                row(0x5FEA4, 1)[0],
                read(0x52484 + 4 * v)[0],
                read(0x52E24)[0],
                read(0x54568)[0],
                read(0x54554)[0],
                row(base, n * width + 1),
                read(0x60AA0 + 4 * v, 4 * n)[::4],
                read(0x6010C, n + 1),
                read(0x63A84, n),
            )
            proposals.append(p)
            pred = independent[len(proposals) - 1]
            check("stream", pred.state, read(0x57AE0)[0] & 0xFFFFFFFF)
            check("failed", pred.proposal is None, bool(p.failed))
            if pred.proposal:
                # A failed first window can leave an out-of-range rhythm word.
                # The model represents all such unusable masks with one sentinel.
                rhythms = tuple(min(x, 1 << width) for x in p.rhythms)
                check("proposal", pred.proposal, replace(p, rhythms=rhythms))
        else:
            p = proposals[-1]
            penalty = review(p)
            check("score", penalty, signed(m.reg_read(UC_ARM_REG_R0)))
            line = reviewed_line(p)
            check("reviewed line", line, row(base, len(p.line)))
            penalties.append(penalty)
            pred = independent[len(proposals) - 1]
            if pred.proposal:
                check("independent penalty", pred.penalty, penalty)
                check("independent reviewed line", pred.line, line)
            expected = retry(penalty, len(penalties), len(p.rhythms), True)
            check("independent retry", not pred.accepted, expected)

    base = 0
    for pc in (0x132BC, 0x132C0):
        m.hook_add(UC_HOOK_CODE, trace, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0x13310, timeout=30_000_000)
    check("stop", 0x13310, m.reg_read(UC_ARM_REG_PC))
    check("accepted", expected, False)
    check("accepted attempt", len(independent), len(proposals))
    check("final line", independent[-1].line, row(base, len(proposals[-1].line)))
    if show:
        print(f"Fugue {seed}   {len(proposals[0].rhythms)} units")
        print("Attempt  Penalty  Allowed  Decision   First eight attacks (MIDI)")
        for i, (p, cost) in enumerate(zip(proposals, penalties), 1):
            allowed = (i + 1) * len(p.rhythms) // 64
            verdict = "retry" if i < len(penalties) else "accept"
            pitches = [x + 24 for x in reviewed_line(p) if x > 0][:8]
            sample = "failed search" if p.failed else " ".join(map(str, pitches))
            print(f"{i:7}  {cost:7}  {allowed:7}  {verdict:9}  {sample}")
    return (
        seed,
        len(proposals[0].rhythms),
        penalties,
        sum(paired(p) for p in proposals),
        len(independent),
        sum(x.proposal is None for x in independent),
        sum(x.recovered for x in independent),
        int(independent[-1].recovered),
        fingerprint(independent),
    )


def attempt(seed):
    try:
        return verify(seed)
    except Exception as exc:
        return seed, repr(exc)


def sweep(count, jobs):
    totals = Counter()
    digest = sha256()
    failures = 0
    subjects = []
    with ProcessPoolExecutor(jobs) as pool:
        for record in pool.map(attempt, range(count)):
            if len(record) == 2:
                failures += 1
                print(record, file=sys.stderr, flush=True)
                continue
            (
                seed,
                span,
                penalties,
                pairs,
                generated,
                failed,
                recovered,
                accepted_after_failure,
                result,
            ) = record
            subjects.append(result)
            totals.update(
                prefix_failures=recovered, accepted_after_prefix_failure=accepted_after_failure
            )
            totals[f"generated_{span}"] += generated
            totals.update(generated=generated, failed_searches=failed)
            totals.update(
                reviews=len(penalties),
                retries=len(penalties) - 1,
                paired=pairs,
                first_pass=int(len(penalties) == 1),
            )
            totals[f"span_{span}"] += 1
            digest.update((json.dumps(record, separators=(",", ":")) + "\n").encode("ascii"))
    if failures:
        raise AssertionError(f"{failures} comparisons failed")
    return dict(
        first_seed=0,
        count=count,
        totals=totals,
        sha256=digest.hexdigest(),
        independent_sha256=combine(subjects),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--count", type=int, default=128)
    mode.add_argument("--seed", type=int, help="print one subject review table")
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    if not 1 <= args.count <= 65536 or args.jobs < 1:
        cli.error("Use a positive worker count and 1 to 65536 seeds")
    if args.seed is None:
        print(json.dumps(sweep(args.count, args.jobs), indent=2, sort_keys=True))
    elif 0 <= args.seed <= 65535:
        verify(args.seed, show=True)
    else:
        cli.error("Use a seed between 0 and 65535")
