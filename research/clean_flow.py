"""Convert reducible control flow to nested loops, guards and selections."""

from collections import Counter

from .clean_ir import Block


def simplify(graph, entry):
    def follow(a):
        seen = set()
        while not graph[a].ops and len(graph[a].edges) == 1 and a not in seen:
            seen.add(a)
            a = graph[a].edges[0]
        return a

    entry = follow(entry)
    incoming = Counter({entry: 1})
    todo = [entry]
    seen = set()
    while todo:
        a = todo.pop()
        if a in seen:
            continue
        seen.add(a)
        b = graph[a]
        b.edges = [follow(t) for t in b.edges]
        if len(b.edges) == 2 and b.edges[0] == b.edges[1]:
            b.edges.pop()
            b.test = ""
        incoming.update(b.edges)
        todo.extend(b.edges)
    todo = [entry]
    nodes = {}
    while todo:
        a = todo.pop()
        if a in nodes:
            continue
        b = graph[a]
        while len(b.edges) == 1 and incoming[b.edges[0]] == 1:
            child = graph[b.edges[0]]
            b = Block(b.ops + child.ops, child.test, child.edges)
        nodes[a] = b
        todo.extend(b.edges)
    return nodes, entry


def components(g, entry):
    stack = []
    active = set()
    clock = {}
    low = {}

    def dfs(v):
        low[v] = clock[v] = len(clock)
        stack.append(v)
        active.add(v)
        for t in g[v].edges:
            if t not in clock:
                yield from dfs(t)
                low[v] = min(low[v], low[t])
            elif t in active:
                low[v] = min(low[v], clock[t])
        if low[v] == clock[v]:
            part = set()
            while v not in part:
                t = stack.pop()
                active.remove(t)
                part.add(t)
            if len(part) > 1 or v in g[v].edges:
                yield v, part

    yield from dfs(entry)


def indent(body):
    return ["    " + x for x in body]


def neg(s):
    # Invert a pair of simple predicates using short-circuit logic.
    if s.count(" || ") + s.count(" && ") == 1 and "?" not in s:
        op = " || " if " || " in s else " && "
        left, right = s.split(op)
        if left.count("(") == left.count(")"):
            return neg(left) + (" && " if op == " || " else " || ") + neg(right)
    if s.startswith("!(") and s.endswith(")") and s.count("(") == 1:
        return s[2:-1]
    for op, inv in [
        ("==", "!="),
        ("!=", "=="),
        (">=", "<"),
        ("<=", ">"),
        (">", "<="),
        ("<", ">="),
    ]:
        if " " + op + " " in s and all(x not in s for x in ["&&", "||", "?"]):
            return s.replace(" " + op + " ", " " + inv + " ", 1)
    return "!(" + s + ")"


def combine(g, entry):
    """Fold side-effect-free test chains to short-circuit expressions."""
    incoming = Counter(t for b in g.values() for t in b.edges)
    for a, b in g.items():
        if len(b.edges) != 2:
            continue
        while True:
            for i, t in enumerate(b.edges):
                c = g[t]
                common = b.edges[1 - i]
                if (
                    t == entry
                    or c.ops
                    or incoming[t] != 1
                    or t == a
                    or len(c.edges) != 2
                    or common not in c.edges
                ):
                    continue
                if len(b.test) + len(c.test) > 107:
                    continue
                j = 1 - c.edges.index(common)
                if c.edges[j] == t:
                    continue
                op = " && " if i == 0 else " || "
                s = c.test if i == j else neg(c.test)

                def term(x):
                    return "(" + x + ")" if ("||" in x or "&&" in x) else x

                b.test = term(b.test) + op + term(s)
                b.edges[i] = c.edges[j]

                break
            else:
                break

    pending = [entry]
    reachable = set()
    while pending:
        a = pending.pop()
        if a not in reachable:
            reachable.add(a)
            pending.extend(g[a].edges)
    for k in set(g) - reachable:
        del g[k]


def conditional(test, yes, no):
    if not yes and not no:
        return []
    if not yes or (no and len(no) < len(yes)):
        yes, no = no, yes
        test = neg(test)
    ans = ["if (" + test + ") {"] + indent(yes)
    if no:
        if yes[-1].strip() in ("break;", "continue;") or yes[-1].startswith("return "):
            return ans + ["}"] + no
        ans += ["} else {"] + indent(no)
    return ans + ["}"]


def dag(g, entry, flags):
    # Factor suffixes at the first common postdominator.
    paths = {None: [None]}

    def path(a):
        if a not in paths:
            nexts = [path(t) for t in g[a].edges] or [[None]]
            common = set.intersection(*(set(x) for x in nexts))
            paths[a] = [a] + [x for x in nexts[0] if x in common]
        return paths[a]

    path(entry)

    def emit(a, end):
        out = []
        while a != end:
            node = g[a]
            out += node.ops
            join = paths[a][1]
            if len(node.edges) == 2:
                out += conditional(node.test, *(emit(t, join) for t in node.edges))
            elif len(node.edges) > 2:
                choices = {}
                for i, t in enumerate(node.edges[:-1]):
                    if t != node.edges[-1]:
                        choices.setdefault(t, []).append(i)
                # A C switch would swallow a break belonging to an enclosing loop.
                tail = emit(node.edges[-1], join)
                for t, indices in reversed(list(choices.items())):
                    match = " || ".join(f"({node.test}) == {i}" for i in indices)
                    tail = (
                        ["if (" + match + ") {"]
                        + indent(emit(t, join))
                        + (["} else {"] + indent(tail) + ["}"] if tail else ["}"])
                    )
                out += tail
            a = join
            if len(out) > 60000:
                raise RuntimeError("excessive expansion")
        return out

    try:
        code = emit(entry, None)
        if len(code) <= sum(len(n.ops) + 2 for n in g.values()) * 1.35 + 20:
            return code
    except RuntimeError:
        pass

    # When two tests enter the same tail but either may also exit early,
    # indicating which tail is needed avoids exponentially copying its body.
    order = []
    seen = set()

    def visit(a):
        if a in seen:
            return
        seen.add(a)
        for t in g[a].edges:
            visit(t)
        order.append(a)

    visit(entry)
    order.reverse()
    pred = {k: set() for k in order}
    dom = {}
    for a in order:
        dom[a] = {a}
        if pred[a]:
            dom[a].update(set.intersection(*(dom[k] for k in pred[a])))
        for t in g[a].edges:
            pred[t].add(a)
    joins = {a: [] for a in order}
    guards = {}
    for t in order:
        if len(pred[t]) < 2:
            continue
        owner = max(dom[t] - {t}, key=lambda k: len(dom[k]))
        joins[owner].append(t)
        if t not in paths[owner]:
            guards[t] = "takeBranch" + str(len(flags) + 1)
            flags.append(guards[t])

    def block(a):
        def edge(t):
            if t in guards:
                return [guards[t] + " = 1;"]
            if len(pred[t]) > 1:
                return []
            return block(t)

        node = g[a]
        out = list(node.ops)
        for t in joins[a]:
            if t in guards:
                out.append(guards[t] + " = 0;")
        if len(node.edges) == 1:
            out += edge(node.edges[0])
        elif len(node.edges) == 2:
            out += conditional(node.test, *(edge(t) for t in node.edges))
        elif len(node.edges) > 2:
            tail = edge(node.edges[-1])
            for i, t in reversed(list(enumerate(node.edges[:-1]))):
                tail = conditional(f"({node.test}) == {i}", edge(t), tail)
            out += tail
        for t in joins[a]:
            code = block(t)
            if t in guards:
                out += ["if (" + guards[t] + ") {"] + indent(code) + ["}"]
            else:
                out += code
        return out

    return block(entry)


def structure(g, entry, flags):
    g = dict(g)
    for head, group in list(components(g, entry)):
        assert all(
            t == head or t not in group
            for k, b in g.items()
            if k not in group
            for t in b.edges
        )
        exits = sorted({t for k in group for t in g[k].edges if t not in group})
        assert 1 <= len(exits) <= 3
        inner = {-1: Block(["continue;"])}
        flag = ""
        if len(exits) > 1:
            flag = "loopOutcome" + str(len(flags) + 1)
            flags.append(flag)
        for i, t in enumerate(exits):
            inner[-2 - i] = Block(([f"{flag} = {i};"] if flag else []) + ["break;"])
        for k in sorted(group):
            b = g.pop(k)
            inner[k] = Block(
                b.ops,
                b.test,
                [
                    -1 if t == head else t if t in group else -2 - exits.index(t)
                    for t in b.edges
                ],
            )
        # Unique synthetic terminals keep nested break scopes separate.
        convert = {k: k - 100 for k in inner if k < 0}
        inner = {
            convert.get(k, k): Block(
                v.ops, v.test, [convert.get(t, t) for t in v.edges]
            )
            for k, v in inner.items()
        }
        body = structure(inner, head, flags)
        if body[-1] == "continue;":
            body.pop()
        if (
            len(body) >= 3
            and body[0].startswith("if (")
            and body[1:3] == ["    break;", "}"]
        ):
            line = "while (" + neg(body[0][4:-3]) + ") {"
            body = body[3:]
        else:
            line = "for (;;) {"
        g[head] = Block(
            [line] + indent(body) + ["}"],
            flag + " == 0" if len(exits) == 2 else flag,
            exits,
        )
    return dag(g, entry, flags)
