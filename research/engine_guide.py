"""Make a local, searchable guide. Only display evidence for the exact C build."""

import json
from hashlib import sha256
from html import escape
from pathlib import Path

from .reconstruct import DEST, START

HERE = Path(__file__).parent

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>C.P.U. Bach · Composition engine</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#172d35;background:#f8f7f2;font:16px/1.55 system-ui,sans-serif}
main{max-width:1080px;margin:auto;padding:3rem 5% 6rem}
h1,h2{font-family:Georgia,serif;font-weight:400;line-height:1.12}
h1{font-size:clamp(2.3rem,6vw,4rem);margin:.6rem 0}h2{margin:.45rem 0;font-size:1.65rem}
a,summary{color:#08655e;text-underline-offset:3px;cursor:pointer}a:hover{color:#973f22}
small{font-size:.78rem;letter-spacing:.085em;text-transform:uppercase;color:#79522c}
p{max-width:80ch;margin:.6em 0}nav{background:#f8f7f2;position:sticky;top:0;border-block:1px solid #bbc7be;padding:1em 0;display:flex;flex-wrap:wrap;align-items:center;gap:.65em}
input,select,button{background:white;color:inherit;font:inherit;border:1px solid #92a69f;border-radius:4px;padding:.45em}
input{flex:1;min-width:12rem}button{cursor:pointer}article{padding:1.5rem 0;border-bottom:1px solid #cdd6cf;scroll-margin-top:11rem}article:target{border-left:4px solid #ad7242;padding-left:1rem}
details{margin-top:.6em}summary{font-weight:550}pre{padding:1.3em;overflow:auto;color:#e8f0e9;background:#152e37;font:14px/1.55 ui-monospace,monospace;tab-size:4}
.links{font-size:.9rem;overflow-wrap:anywhere}code{overflow-wrap:anywhere}details div{padding:.45rem 0}
@media(max-width:620px){nav{position:static}main{padding-top:2rem}article{scroll-margin-top:0}}
</style><main id="top"><small>Partita &nbsp; / &nbsp; Private study copy &nbsp; / &nbsp; US 3DO</small>
<h1>C.P.U. Bach</h1><h2>Inside the offline composition engine</h2>
<p>Follow the path from the menu to a finished movement. Search for a musical idea, a routine name or an address. Expand a function to inspect the compiled C source and its direct calls.</p>
"""

SCRIPT = """<script>
const $=id=>document.getElementById(id), rows=[...document.querySelectorAll('article')];
function filter(){
 const term=$('q').value.toLowerCase().trim().replace(/^0x/,'').replaceAll('_',' ');
 let count=0;
 for(const row of rows){
  row.hidden=!(row.dataset.info.includes(term)&&row.dataset.tags.includes($('kind').value));
  if(!row.hidden)count++;
 }
 $('count').textContent=count+' of '+rows.length;
}
function reset(){ $('q').value='';$('kind').value='';filter() }
$('q').oninput=filter;$('kind').onchange=filter;$('reset').onclick=reset;
function reveal(){
 const el=$(location.hash.slice(1));
 if(el&&el.tagName==='ARTICLE'){if(el.hidden)reset();el.scrollIntoView()}
}
window.onhashchange=reveal;filter();reveal();
</script></main></html>"""


def generate(directory, reports):
    source = (directory / "composer.c").read_text()
    digest = sha256(source.encode()).hexdigest()
    graph = json.loads((directory / "calls.json").read_text())
    checks, regression, fresh = reports
    entries = checks["calls"]
    identifiers = {k[-5:] for k in graph}
    if (
        any(r["source_sha256"] != digest for r in reports)
        or set(entries) != identifiers
        or checks["passed"] != 167
        or any("errors" in r for r in entries.values())
        or not regression["matches_reference"]
        or regression["differences"]
        or fresh["differences"]
    ):
        raise ValueError("Evidence does not validate this build")
    methods = list(START.finditer(source))
    if list(graph) != [m[1] for m in methods]:
        raise ValueError("Source is out of order")
    driver = source.index("static u32 selected_type;")
    callers = {k: [] for k in graph}
    for k, entry in graph.items():
        for callee in entry["calls"]:
            callers[callee].append(k)

    def links(keys):
        return (
            " · ".join(
                f'<a href="#f{k[-5:]}">{k[:-6].replace("_", " ")}</a>' for k in keys
            )
            or "None"
        )

    def code(title, body):
        return f"<details><summary>{title}</summary><pre>{escape(body.strip())}</pre></details>"

    ids = {k[-5:]: k for k in graph}
    path = links(
        [
            ids[a]
            for a in ("31828", "0f54c", "0fc74", "12d94", "27f24", "293e0", "129c0")
        ]
    )
    html = [
        PAGE,
        f'<p class="links">{path}</p>',
        f"""
    <p><b>167 of 167 entries matched ARM.</b> Each was checked on one captured input.
    The corpus matched across {regression["movements"]:,} movements. A further {fresh["movements"]}
    matched the ARM workspace directly on five additional seeds.</p>
    <details><summary>Scope and evidence</summary>
    <p>39 routines have handwritten implementations. The other 128 use structured translations with register variables and residual jumps. All use an initialized table file from the local US disc. The confidence label describes the interpretation of the routine. Passing a case establishes agreement on that input only.</p>
    <p>The direct comparison covers the return register, saved registers, stack pointer, active caller stack and 134,408 workspace bytes. The form selector stops at composition entry. The composer and three multi-movement wrappers stop at the first movement boundary. Playback, six external services and live timing are outside the test.</p>
    <p>The call links show static relationships in the original worker, including paths beyond those stops. A synthetic input exercises an entry outside the normal regression corpus. Keep this file and the generated C private.</p>
    <p>C source SHA-256 &nbsp; <code>{digest}</code></p></details>""",
        code("Memory layout and runtime", source[: methods[0].start()]),
        code("Offline driver", source[driver:]),
        """
    <nav><input id="q" type="search" aria-label="Find a function" placeholder="Find a function, idea or address">
    <select id="kind" aria-label="Filter functions"><option value="">All functions</option>
    <option>handwritten</option><option>translated</option><option>synthetic</option>
    <option value="medium">Medium confidence</option><option value="boundary">Stop boundary</option>
    </select><button id="reset">Clear</button><span id="count">167 of 167</span></nav>""",
    ]
    for i, m in enumerate(methods):
        k, address = m.groups()
        row, record = graph[k], entries[address]
        origin = record["origin"]
        how = (
            "synthetic"
            if origin == "synthetic"
            else f"seed {origin[0]}, menu {origin[1]}"
        )
        stop = {
            "31828": "composition entry",
            "0f54c": "movement boundary",
            "1bbc0": "movement boundary",
            "45644": "movement boundary",
            "492ec": "movement boundary",
        }.get(address, "return")
        flags = f"{row['implementation']} {row['confidence']} {how} {'boundary' if stop != 'return' else ''}"
        title = row["name"].replace("_", " ").capitalize()
        search = escape(f"{address} {title} {row['description']}".lower(), quote=True)
        body = source[
            m.start() : methods[i + 1].start() if i + 1 < len(methods) else driver
        ]
        html.append(f"""<article id="f{address}" data-tags="{flags}" data-info="{search}">
        <small><a href="#f{address}">0x{address}</a> &nbsp; / &nbsp; {row["implementation"]} &nbsp; / &nbsp; {row["confidence"]} confidence</small>
        <h2>{title}</h2><p>{escape(row["description"])}</p>
        <div class="links"><b>ARM match</b> &nbsp; {how} · stop at {stop} · {record["changed_bytes"]:,} changed bytes in workspace and caller stack</div>
        <details><summary>Call graph and evidence</summary><div class="links"><b>Called by</b> &nbsp; {links(callers[k])}<br>
        <b>Calls</b> &nbsp; {links(row["calls"])}<br>
        <b>Input SHA-256</b> &nbsp; <code>{record["input_sha256"]}</code><br>
        <b>Result SHA-256</b> &nbsp; <code>{record["output_sha256"]}</code></div></details>""")
        html.extend(
            [
                code(f"Read C · {row['instructions']:,} original locations", body),
                "</article>",
            ]
        )
    (directory / "index.html").write_text("".join(html) + SCRIPT)


if __name__ == "__main__":
    generate(
        DEST,
        [
            json.loads((HERE / f"engine-{name}.json").read_text())
            for name in ("calls", "corpus", "arm")
        ],
    )
