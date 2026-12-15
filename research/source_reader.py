"""Build a private, offline, navigable copy of the generated C."""

import re
from html import escape


def generate(directory, graph):
    source = (directory / "composer.c").read_text()
    sections = re.split(r"(?=^static void \w+_[0-9a-f]{5}\(void\) \{)", source, flags=re.M)
    assert len(sections) == len(graph) + 1
    main = sections[-1].index("static u32 selected_type;")
    sections[-1], driver = sections[-1][:main], sections[-1][main:]
    calls = {key: [] for key in graph}
    for key, item in graph.items():
        for target in item["calls"]:
            calls[target].append(key)

    def link(key):
        return f'<a href="#{key}">{key}</a>'

    def links(row):
        return " · ".join(map(link, row)) or "—"

    def linked(body):
        def ref(m):
            word = m[0]
            if word in graph:
                return link(word)
            if word.startswith("L_"):
                if body[m.end() : m.end() + 1] == ":":
                    return f'<b id="{word}">{word}</b>'
                return link(word)
            return word

        # Match branch labels on escaped text, including labels inside switches.
        body = escape(body)
        return re.sub(r"\b\w+_[0-9a-f]{5}\b", ref, body)

    nav = sorted(graph, key=lambda k: (k.startswith("routine_"), k))
    html = [
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Partita · Local composition source</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#193a39;background:#fffdf8;font:16px/1.5 system-ui}
a{color:#05665c}nav{position:fixed;width:18rem;inset:0 auto 0 0;overflow:auto;background:#e9f1ec;padding:1rem}
nav a{display:block;padding:.2rem;text-decoration:none;font:14px/1.5 monospace}input{padding:.6rem;width:100%;margin:1rem 0}
main{margin-left:18rem;padding:1.5rem 3vw;max-width:80rem}h1,h2{font:normal 2em Georgia,serif;overflow-wrap:anywhere}
h2{font-size:1.6em}section{margin:3rem 0;overflow-wrap:anywhere}pre{overflow:auto;padding:1rem;background:#f2f1eb;line-height:1.4;font-size:14px}
pre a{color:#97602c}b:target,section:target h2{background:#ffe59f}small{letter-spacing:.1em}
@media(max-width:760px){nav{position:static;width:auto;max-height:30vh}main{margin:0}pre{font-size:12px}}
</style><nav><strong>Composition source</strong>
<input type="search" aria-label="Find routine" placeholder="Filter by name or address">
<a href="#start">Overview</a><a href="#driver">Score driver</a>"""
    ]
    html.extend(f"<div>{link(k)}</div>" for k in nav)
    html.append("""</nav><main id="start"><small>PARTITA &nbsp; / &nbsp; PRIVATE STUDY</small>
<h1>Inside the music generator</h1>
<p>This is locally generated C from the US disc. Keep this file and its companion data private. Function labels are editorial. Each suffix is the original entry address in hexadecimal.</p>
<p>Start at the <a href="#driver">driver</a> or follow a fugue through these routines.</p>""")
    html.append(
        links(
            [
                k
                for stem in (
                    "compose",
                    "fugue",
                    "section",
                    "patterned_subject",
                    "phrase",
                    "melody_search",
                    "subject_penalty",
                    "finalize_score",
                )
                for k in graph
                if k.rsplit("_", 1)[0] == stem
            ]
        )
    )
    html.append(
        """<p>Each function below links to its direct callers and callees. Register variables preserve the original calling convention. A label beginning with L marks a jump target. The runtime implements checked big-endian memory access. The generated C contains no instruction dispatch loop.</p>"""
    )
    html.append(
        "<details><summary>Runtime and named addresses</summary><pre>"
        + escape(sections[0])
        + "</pre></details>"
    )
    html.append(
        '<section id="driver"><h2>Score driver</h2><pre>' + linked(driver) + "</pre></section>"
    )
    for key, body in zip(graph, sections[1:]):
        assert body.startswith("static void " + key + "(")
        item = graph[key]
        html.append(
            f'<section id="{key}"><small>{item["instructions"]} LOCATIONS</small><h2>{key}</h2>'
        )
        html.append(
            "<p>Called by &nbsp;"
            + links(calls[key])
            + "<br>Calls &nbsp;"
            + links(item["calls"])
            + "</p>"
        )
        html.append(
            "<pre>" + linked(body) + '</pre><a href="#start">Back to overview</a></section>'
        )
    html.append("""</main><script>
const input=document.querySelector('input');
input.oninput=()=>{const q=input.value.trim().toLowerCase().replace(/^0x/,'');
for(const item of document.querySelectorAll('nav div'))item.hidden=!item.textContent.toLowerCase().includes(q)};
</script></html>""")
    (directory / "index.html").write_text("".join(html))
