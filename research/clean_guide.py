"""Browse the new C bodies alongside both replay records, offline."""

import json
import re
from hashlib import sha256
from html import escape

from .clean_ir import HERE, OUT
from .engine_guide import PAGE, SCRIPT
from .reconstruct import catalog


def validate(reports, digest):
    calls, corpus, arm = reports
    keys = set(catalog())
    manual = set(
        re.findall(
            r"static void f_(\w+)\(void\)", (HERE / "engine_primitives.h").read_text()
        )
    )
    if any(r["source_sha256"] != digest for r in reports):
        raise ValueError("Evidence belongs to a different C file")
    if (
        set(calls["targets"]) != keys - manual
        or calls["passed"] != 167
        or calls["failures"]
        or calls["rewrites_passed"] != 128
        or set(calls["passes"]) != {"42", "15731"}
        or calls["helpers"] != json.loads((HERE / "native-helpers.json").read_text())
    ):
        raise ValueError("Incomplete call checks")
    pairs = set()
    for rows in calls["passes"].values():
        if set(rows) != keys:
            raise ValueError("Missing function")
        for k, r in rows.items():
            if "error" in r or r["reference"] != r["actual"]:
                raise ValueError(k)
            pairs.add((k, r["input"]))
    if len(pairs) != calls["distinct_inputs"]:
        raise ValueError("Inconsistent input count")
    if (
        not corpus["matches_reference"]
        or corpus["differences"]
        or arm["differences"]
        or corpus["movements"] != 2176
        or arm["movements"] != 306
        or corpus["grid_digest"]
        != json.loads((HERE / "validation.json").read_text())["grid_digest"]
    ):
        raise ValueError("Incomplete movement checks")


def generate(directory=OUT):
    source = (directory / "composer.c").read_text()
    digest = sha256(source.encode()).hexdigest()
    reports = [
        json.loads((directory / f"clean-{n}.json").read_text())
        for n in ("calls", "corpus", "arm")
    ]
    validate(reports, digest)
    calls, corpus, arm = reports
    info = catalog()
    methods = list(re.finditer(r"^/\* ([\da-f]{5})  ", source, re.MULTILINE))
    if [m[1] for m in methods] != list(info):
        raise ValueError("Source order")
    end = source.index("int main(int argc")
    sections = {
        m[1]: source[
            m.start() : methods[i + 1].start() if i + 1 < len(methods) else end
        ].strip()
        for i, m in enumerate(methods)
    }
    names = {entry["name"]: k for k, entry in info.items()}
    outgoing = {}
    for k, section in sections.items():
        body = section.split("{", 1)[1]
        outgoing[k] = sorted(
            {names[s] for s in re.findall(r"\b(\w+)\(", body) if s in names}
        )

    def links(keys):
        return (
            " · ".join(
                f'<a href="#f{k}">{info[k]["name"].replace("_", " ")}</a>' for k in keys
            )
            or "None"
        )

    def panel(label, text):
        return f"<details><summary>{label}</summary><pre>{escape(text.strip())}</pre></details>"

    page = [
        PAGE,
        f"""
<p class="links">{links(["31828", "0f54c", "0fc74", "12d94", "214d4", "27f24", "375a8", "129c0"])}</p>
<p><b>128 rewritten · 0 remaining</b><br>All 167 functions matched on two ARM replay passes covering {calls["distinct_inputs"]} distinct input cases. The C contains no emulated register operations, labels or jumps between blocks.</p>
<details><summary>What the tests establish</summary>
<p>The direct tests compare the result word, live caller memory and {calls["workspace_bytes"]:,} workspace bytes. Each pass uses 155 captured calls and 12 synthetic cases. Both passes reuse some inputs. A separate sequence test checks the rarely used helpers.</p>
<p>{arm["movements"]} movements matched the ARM workspace on 18 seeds. The earlier native worker also matched across {corpus["movements"]:,} movements, including the archived ARM grid digest. These tests overlap. Passing the tested cases does not establish equivalence on every branch.</p>
<p>The C uses the local disc tables. The parameter <code>work</code> addresses temporary buffers. The one-word result preserves the value visible at the stop point, even for actions whose callers ignore it. Confidence describes the inferred musical role.</p>
<p>Playback and six external services are outside the offline worker. The menu stops at composition entry. Multi-movement orchestration stops at the first movement boundary. Keep this copy private.</p>
<div class="links">C source SHA-256 &nbsp; <code>{digest}</code></div></details>""",
        panel("Runtime, score layout and signatures", source[: methods[0].start()]),
        panel("Offline driver", source[end:]),
        """
<nav><input id="q" type="search" aria-label="Find a function" placeholder="Search by function, parameter, idea or address">
<select id="kind" aria-label="Filter functions"><option value="">All functions</option>
<option value="rewrite">128 rewrites</option><option value="helper">39 earlier helpers</option>
<option value="synthetic">Synthetic inputs</option><option value="boundary">Stop boundaries</option>
<option value="medium">Medium confidence</option></select>
<button id="reset">Clear</button><span id="count">167 of 167</span></nav>""",
    ]
    for k, row in info.items():
        origin = "rewrite" if k in calls["targets"] else "helper"
        stop = {
            "31828": "composition entry",
            **dict.fromkeys(
                ["0f54c", "1bbc0", "45644", "492ec"], "first movement boundary"
            ),
        }.get(k, "return")
        tags = [origin, row["confidence"]]
        if stop != "return":
            tags.append("boundary")
        namestr = row["name"].replace("_", " ")
        signature = next(
            line for line in sections[k].splitlines() if row["name"] + "(" in line
        )
        search = escape(
            (k + " " + namestr + " " + row["description"] + " " + signature).lower(),
            quote=True,
        )
        evidence = []
        for i, rows in enumerate(calls["passes"].values(), 1):
            record = rows[k]
            where = record["origin"]
            if where == "synthetic":
                tags.append(where)
            else:
                where = f"seed {where[0]}, selection {where[1]}"
            evidence.append(f"""<p><b>Pass {i}</b> · {where} · {record["changed_bytes"]:,} changed bytes<br>
            Input SHA-256 &nbsp; <code>{record["input"]}</code><br>
            Matching ARM and C SHA-256 &nbsp; <code>{record["actual"]}</code></p>""")
        page.append(f"""<article id="f{k}" data-tags="{" ".join(tags)}" data-info="{search}">
        <small><a href="#f{k}">0x{k}</a> &nbsp; / &nbsp; {origin} &nbsp; / &nbsp; {row["confidence"]} confidence</small>
        <h2>{namestr.capitalize()}</h2><p>{escape(row["description"])}</p>
        <div class="links"><b>Both ARM passes matched</b> · stop at {stop}</div>
        {panel("Read C", sections[k])}
        <details><summary>Call graph and test inputs</summary><div class="links">
        <b>Called by</b> &nbsp; {links(a for a in outgoing if k in outgoing[a])}<br>
        <b>Calls</b> &nbsp; {links(outgoing[k])}{"".join(evidence)}</div></details></article>""")
    (directory / "index.html").write_text("".join(page) + SCRIPT)


if __name__ == "__main__":
    generate()
