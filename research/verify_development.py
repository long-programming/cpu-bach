"""Check the complete fugue prefix through the episode after the third exposition against the US worker."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

from .development_sweep import generate, main
from .original import machine
from .verify_restatement import enable_startup
from .verify_subject import image
from .verify_voicing import GRID, STRIDE, words

ROUTES = {
    0xE114: "exchange",
    0x25BA4: "relay",
    0x44B18: "chain",
    0x24D24: "free",
    0x44258: "fifths",
    0x44768: "dominants",
}


def verify(
    seed,
    *,
    playback=False,
    home=None,
    instrument=None,
    connection=False,
    late_at=None,
    observation=None,
    middle=False,
    continuation=False,
    cadence=False,
    reprise=False,
    response=False,
    resolution=False,
    bass_return=False,
    modulation=False,
    arrival=False,
    stretto=False,
    closing_exchange=False,
    third_exposition=False,
    third_episode=False,
    episode_late_at=None,
):
    if late_at is not None and not (
        (
            connection
            or middle
            or continuation
            or cadence
            or reprise
            or response
            or resolution
            or bass_return
            or modulation
            or arrival
            or stretto
            or closing_exchange
            or third_exposition
            or third_episode
        )
        and playback
    ):
        raise ValueError("Use the timed comparison with the connection and player startup")
    if episode_late_at is not None and not (
        (
            continuation
            or cadence
            or reprise
            or response
            or resolution
            or bass_return
            or modulation
            or arrival
            or stretto
            or closing_exchange
            or third_exposition
            or third_episode
        )
        and playback
        and episode_late_at > 0
    ):
        raise ValueError("Use a positive path number in the episode after the middle entry")
    if observation is not None and (
        not connection
        or middle
        or continuation
        or cadence
        or reprise
        or response
        or resolution
        or bass_return
        or modulation
        or arrival
        or stretto
        or closing_exchange
        or third_exposition
        or third_episode
    ):
        raise ValueError("Observe the player only during a connection")
    result = generate(
        seed,
        playback=playback,
        home=home,
        instrument=instrument,
        connection=connection,
        late_at=late_at,
        middle=middle,
        continuation=continuation,
        cadence=cadence,
        reprise=reprise,
        response=response,
        resolution=resolution,
        bass_return=bass_return,
        modulation=modulation,
        arrival=arrival,
        stretto=stretto,
        closing_exchange=closing_exchange,
        third_exposition=third_exposition,
        third_episode=third_episode,
        episode_late_at=episode_late_at,
    )
    begin, end = (0xFE48, 0xFEAC) if connection else (0xFE44, 0xFE48)
    if middle:
        begin, end = 0xFEAC, 0xFED8
    if continuation:
        connection = middle = False
        begin, end = 0xFED8, 0xFEFC
    if cadence:
        connection = middle = False
        begin, end = 0xFEFC, 0xFF5C
    if reprise:
        connection = middle = False
        begin, end = 0xFF5C, 0x1127C
    ends = (end,)
    if response:
        connection = middle = False
        begin = 0x1127C
        ends = (0x11458, 0x11A20, 0x116E0, 0x11C24)
    begins = (begin,)
    if resolution:
        connection = middle = False
        begins = (0x11458, 0x11A20, 0x116E0, 0x11C24)
        ends = (0x11778, 0x11C9C)
    if bass_return:
        connection = middle = False
        begins = (0x11778, 0x11C9C)
        ends = (0xFFC4,)
    if modulation:
        connection = middle = False
        begins = (0xFFC4,)
        ends = (0x10000,)
    if arrival:
        connection = True
        middle = False
        begins = (0x10000,)
        ends = (0x10064,)
    if stretto:
        connection = middle = False
        begins = (0x10064,)
        ends = (0x10094,)
    if closing_exchange:
        connection = middle = False
        begins = (0x10094,)
        ends = (0x10154,)
    if third_exposition:
        connection = middle = False
        begins = (0x10154,)
        ends = (0x10188, 0x101B0)
    if third_episode:
        connection = middle = False
        begins = (0x10154, 0x10188)
        ends = (0x101B0,)
    sources = []
    m = machine(image(), seed, 2)
    if instrument is not None:
        m.mem_write(0x5496C, struct.pack(">i", instrument))
    w, start, n = result["width"], result["start"], result["span"]
    reached_reprise = not (response or resolution or bass_return)
    active = False
    clock_window = None
    routes = []
    scores = ()
    done = False
    trials = []
    bass_model = None

    def read(address, count=1):
        return words(m.mem_read(address, count * 4), 0, count)

    def signed(address, n):
        return struct.unpack(f"{n}b", m.mem_read(address, n))

    def check(name, actual):
        if result[name] != actual:
            raise AssertionError((name, result[name], actual))

    def capture(m, pc, *_):
        nonlocal bass_model, active, done, scores, voice, unit, reached_reprise
        # The same answer routine runs in the first exposition.
        if not reached_reprise:
            reached_reprise = pc == 0xFF5C
            return
        if pc in begins:
            if third_episode and pc == 0x10154 and read(0x52E28)[0] < 6 and w <= 6:
                return
            active = True
            check("start", read(0x52E08)[0])
            check("before", read(0x57AE0)[0] & 0xFFFFFFFF)
        elif not active:
            return
        elif pc == 0x12618:
            stack = m.reg_read(UC_ARM_REG_SP)
            bass_model = "inversion" if read(stack + 4)[0] == 17 else "subject"
        elif pc in (0x11458, 0x11A20) and third_exposition:
            sources.append(pc)
        elif pc == 0x419C:
            sources.append(pc)
        elif pc == 0x23F84:
            if connection and not routes:
                sources.append(m.reg_read(UC_ARM_REG_R1))
        elif pc in ROUTES:
            routes.append(ROUTES[pc])
        elif pc == 0x22C54:
            if (
                not (
                    reprise or response or resolution or bass_return or stretto or third_exposition
                )
                and (not routes or routes[-1] not in ("free", "fifths", "dominants"))
                and not (connection and not routes)
            ):
                return
            grades = tuple(v for v in read(0x541D0, 3) if v != -9999)
            if third_exposition:
                scores += (grades,)
            elif resolution:
                if m.reg_read(UC_ARM_REG_R1) == 3:
                    scores += (grades,)
            else:
                scores = grades
        elif pc == 0x27688:
            if middle:
                check(
                    "transferred",
                    (
                        read(0x6010C + start * 4, n + 1),
                        signed(GRID + STRIDE + start * w, n * w + 1),
                    ),
                )
            voice = m.reg_read(UC_ARM_REG_R2)
            unit = m.reg_read(UC_ARM_REG_R3)
        elif pc == 0x28E98:
            length = read(0x52478)[0]
            trial = (
                voice,
                length,
                read(0x57AE0)[0] & 0xFFFFFFFF,
                not read(0x54554)[0],
                signed(GRID + STRIDE * voice + unit * w, length * w + 1),
            )
            if len(trials) >= len(result["trials"]):
                raise AssertionError(("extra", len(trials), trial))
            expected = result["trials"][len(trials)]
            if trial != expected:
                raise AssertionError(("trial", len(trials), expected, trial))
            trials.append(trial)
        else:
            check("trials", tuple(trials))
            if (
                cadence
                or reprise
                or response
                or resolution
                or bass_return
                or modulation
                or arrival
                or stretto
                or closing_exchange
                or third_exposition
                or third_episode
            ):
                check("suggestions", read(0x53BD8, 12))
                check("suggestion_keys", read(0x53C08, 12))
            if third_episode:
                route = routes[-1] if routes else "skip"
                if route == "chain":
                    route += " + compressed" if trials[-1][1] > trials[0][1] else " + ordinary"
                check("route", route)
                check("abandoned", len(routes) > 1 and routes[0] == "chain")
            elif third_exposition:
                route = "skip"
                if pc == 0x10188:
                    mid = read(0x630F0 + 4 * start)[0] & 1
                    direct = any(z in (0x11458, 0x11A20) for z in sources)
                    leader = "middle" if mid else "upper"
                    answer = "direct" if direct else "retry"
                    link = "exchange" if mid else "variations" if direct else "link"
                    route = f"inverted {leader} / {answer} / {link}"
                check("route", route)
            elif closing_exchange:
                route = routes[-1]
                if 0x419C in sources:
                    route += " + compressed" if trials[-1][1] == 4 else " + ordinary"
                check("route", route)
            elif stretto:
                check("route", "stretto")
            elif bass_return:
                check("route", bass_model)
            elif resolution:
                check("route", "exchange" if pc == 0x11C9C else "variations" if scores else "link")
            elif response:
                route = "direct" if pc in (0x11458, 0x11A20) else "retry" if scores else "bridge"
                check("route", route)
                check("abandoned", route == "retry")
            elif reprise:
                voice = read(0x630F0 + start * 4)[0] & 1
                check("route", ("inverted " if scores else "") + ("middle" if voice else "upper"))
            elif cadence:
                check(
                    "route",
                    "skip" if not trials else "compressed" if trials[0][1] == 4 else "ordinary",
                )
            elif middle:
                check("route", str(read(0x52E28)[0]))
            elif connection:
                check("sources", tuple(sources))
                check("route", routes[-1] if routes else "alternating" if sources else "direct")
                check("abandoned", "relay" in routes)
            else:
                check("route", routes[-1])
                check("abandoned", routes[0] == "chain" and len(routes) > 1)
            check("scores", scores)
            check("state", read(0x57AE0)[0] & 0xFFFFFFFF)
            check("span", read(0x52E08)[0] - start)
            check("keys", signed(0x5FEA4 + start, n + 1))
            check("marks", read(0x630F0 + start * 4, n + 1))
            check("chords", read(0x6010C + start * 4, n + 1))
            check("indices", signed(0x5FC3C + start, n))
            masks = tuple(
                tuple(min(x, 1 << w) for x in read(0x60AA0 + start * 16 + v * 4, 4 * n + 1)[::4])
                for v in range(4)
            )
            check("rhythms", masks)
            for i, line in enumerate(result["opening"]):
                actual = signed(GRID + STRIDE * i, (start + n) * w + 1)
                if actual != line:
                    diff = [
                        (j, x, y)
                        for j, (x, y) in enumerate(zip(line, actual, strict=True))
                        if x != y
                    ]
                    raise AssertionError(("opening", routes, i, diff[:5]))
            done = True
            active = False
            if observation is None:
                m.emu_stop()

    def next_entry(m, pc, *_):
        # Compare the shared note after the next entry has written it.
        # Keep this separate from the independent prediction at 0xfeac.
        rows = [signed(GRID + STRIDE * i, (start + n) * w + 1) for i in range(4)]
        observation["next_boundary"] = [row[-1] for row in rows]
        observation["prior_unchanged"] = all(
            row[:-1] == original[:-1] for row, original in zip(rows, result["opening"], strict=True)
        )
        m.emu_stop()

    if observation is not None:
        m.hook_add(UC_HOOK_CODE, next_entry, begin=0xFED8, end=0xFED8)

    def set_cursor(m, pc, *_):
        # Supply the player position only during the original controller's
        # test. Do not change the program, scores or the stop flag.
        nonlocal clock_window
        if pc in (0xFE48, 0xFEAC, 0xE114, 0xFED8, 0xFEFC):
            clock_window = {0xFE48: late_at, 0xFED8: episode_late_at}.get(pc)
            return
        if clock_window is None and not (observation is not None and active and not routes):
            return
        from .connection import player_late

        origin = read(0x541E0)[0]

        count = read(0x531B8)[0]
        long_lead = bool(read(0x540E4)[0])
        if pc == 0x23470:
            if clock_window is None:
                return
            lead = 20 if long_lead else 12
            cursor = (origin - lead) * w + int(count >= clock_window)
        else:
            tick = read(0x57314)[0]
            expected = (
                count >= 8
                and read(0x541D0)[0] > -9999
                and player_late(tick, origin, w, long_lead=long_lead)
            )
            if bool(read(0x531BC)[0]) != expected:
                raise AssertionError(("stop flag", count, tick, expected))
            if observation is not None:
                observation.update(paths=count, stopped=expected)
            if clock_window is None:
                return
            cursor = -1
        m.mem_write(0x57314, struct.pack(">i", cursor))

    if late_at is not None or episode_late_at is not None or observation is not None:
        for pc in (0xFE48, 0xE114, 0xFEAC, 0xFED8, 0xFEFC, 0x23470, 0x234F0):
            m.hook_add(UC_HOOK_CODE, set_cursor, begin=pc, end=pc)
    voice = unit = None
    if third_exposition:
        for pc in (0x11458, 0x11A20):
            m.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    if closing_exchange:
        m.hook_add(UC_HOOK_CODE, capture, begin=0x419C, end=0x419C)
    if response or resolution or bass_return:
        m.hook_add(UC_HOOK_CODE, capture, begin=0xFF5C, end=0xFF5C)
    if bass_return:
        m.hook_add(UC_HOOK_CODE, capture, begin=0x12618, end=0x12618)
    for pc in (*begins, *ROUTES, 0x23F84, 0x22C54, 0x27688, 0x28E98, *ends):
        m.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    if playback:
        enable_startup(m)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF if home is None else home)
    m.emu_start(0xF54C, 0xFC14, timeout=30_000_000)
    if not done:
        raise AssertionError("Missing end of episode")
    if playback:
        check("flags", signed(0x5741C, 16))
        check("choice", read(0x57418)[0])
    return result


def attempt(
    seed,
    *,
    playback=False,
    connection=False,
    middle=False,
    continuation=False,
    cadence=False,
    reprise=False,
    response=False,
    resolution=False,
    bass_return=False,
    modulation=False,
    arrival=False,
    stretto=False,
    closing_exchange=False,
    third_exposition=False,
    third_episode=False,
):
    try:
        return verify(
            seed,
            playback=playback,
            connection=connection,
            middle=middle,
            continuation=continuation,
            cadence=cadence,
            reprise=reprise,
            response=response,
            resolution=resolution,
            bass_return=bass_return,
            modulation=modulation,
            arrival=arrival,
            stretto=stretto,
            closing_exchange=closing_exchange,
            third_exposition=third_exposition,
            third_episode=third_episode,
        )
    except Exception as exc:
        return seed, repr(exc)


if __name__ == "__main__":
    main(attempt, __doc__)
