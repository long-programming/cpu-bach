"""Exchange after the overlapping entries, with an optional scheduled cadence."""

from dataclasses import replace

from .cadence import cadence
from .development import Development
from .restatement import prior_mask
from .sequence import modulate


def earlier_rhythm(f, x, t, d, passages, end):
    """Read the bass bonus from the transposed indices used by the worker."""
    unit, voice = divmod(end + 10, 4)
    for passage in reversed(passages):
        if passage.part and unit >= passage.part.offset:
            return passage.masks[voice][unit - passage.part.offset]
    return prior_mask(f, x, t, d, unit, voice)


def after_stretto(f, x, t, d, previous, history):
    """Choose whether to aim for the tonic inside the exchange or close separately."""

    def earlier(end):
        return earlier_rhythm(f, x, t, d, history, end)

    closing = bool(f.rng.draw(2))
    model = replace(f, enabled=1)
    exchange = modulate(
        model,
        x,
        t,
        previous,
        same_key=True,
        closing=closing,
        new_key=previous.part.home,
        earlier_mask=earlier,
    )
    route = "relay" if exchange.fallback else "exchange"
    if closing:
        return Development(
            exchange.part,
            exchange.masks,
            exchange.opening,
            route,
            exchange.trials,
            exchange.filled,
            carry=exchange.carry,
        )
    # The cadence was scheduled before any attempt at the exchange. It
    # still runs if the preceding phrase happened to end on the tonic.
    close = cadence(model, x, t, d, history[0], exchange, earlier_mask=earlier)
    return with_cadence(exchange, close, route)


def with_cadence(exchange, close, route):
    """Keep the shared attack of the two phrases only once."""
    a, b = exchange.part, close.part

    def join(left, right):
        return left[:-1] + right

    part = replace(
        b,
        offset=a.offset,
        span=a.span + b.span,
        grid=[join(u, v) for u, v in zip(a.grid, b.grid, strict=True)],
        indices=list(a.indices[: a.span]) + list(b.indices[: b.span]),
        marks=join(a.marks, b.marks),
        chords=join(a.chords, b.chords),
        local_keys=join(a.local_keys, b.local_keys),
    )
    masks = tuple(join(u, v) for u, v in zip(exchange.masks, close.masks, strict=True))
    return Development(
        part,
        masks,
        close.opening,
        route + " + " + close.route,
        exchange.trials + close.trials,
        exchange.filled and close.filled,
    )
