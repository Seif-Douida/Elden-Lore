"""Pack a section's atoms into the fewest balanced pieces that fit the embedding budget."""

from __future__ import annotations

import math
import re
from collections.abc import Callable

from corpus.blocks import Atom

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
SHORT_CHARS = 80  # a piece shorter than this joins a neighbour when it fits (no stray fragments)


def render(atoms: list[Atom]) -> str:
    """Atoms one per line; a table's caption line precedes its first row in the piece."""
    lines: list[str] = []
    last_table = -1
    for atom in atoms:
        if atom.table_id >= 0 and atom.table_id != last_table and atom.table_caption:
            lines.append(atom.table_caption)
        last_table = atom.table_id
        lines.append(atom.text)
    return "\n".join(lines)


def _balanced(units: list[str], room: int, count: Callable[[str], int]) -> list[str]:
    """Units joined into the fewest pieces of at most `room` tokens, of balanced size (so a short
    neighbour of the block can still join the first or last piece)."""
    sizes = [count(u) for u in units]
    for n in range(max(1, math.ceil(sum(sizes) / room)), len(units) + 1):
        bounds = [0, *_cuts(sizes, n), len(units)]
        pieces = [" ".join(units[a:b]) for a, b in zip(bounds, bounds[1:], strict=False)]
        if all(count(p) <= room for p in pieces):
            return pieces
    return units


def _split_oversize(atom: Atom, avail: int, count: Callable[[str], int]) -> list[Atom]:
    """An atom over the budget splits at sentences, and a sentence over it at words."""
    room = avail - (count(atom.table_caption) if atom.table_caption else 0)
    if count(atom.text) <= room:
        return [atom]
    units: list[str] = []
    for sentence in _SENTENCE_END.split(atom.text.replace("\n", " ")):
        if count(sentence) <= room:
            units.append(sentence)
        else:
            units.extend(_balanced(sentence.split(), room, count))
    return [Atom(p, atom.table_caption, atom.table_id) for p in _balanced(units, room, count)]


def _absorb_short(groups: list[list[Atom]], fits: Callable[[list[Atom]], bool]) -> list[list[Atom]]:
    """A piece under SHORT_CHARS joins its smaller neighbour (ties: the previous one) when the
    joined piece still fits; one that fits with neither stays."""
    groups = list(groups)
    i = 0
    while i < len(groups):
        if len(groups) > 1 and len(render(groups[i])) < SHORT_CHARS:
            options = [j for j in (i - 1, i + 1) if 0 <= j < len(groups)]
            options = [j for j in options if fits(groups[min(i, j)] + groups[max(i, j)])]
            if options:
                j = min(options, key=lambda k: (len(render(groups[k])), k))
                lo = min(i, j)
                groups[lo : lo + 2] = [groups[lo] + groups[lo + 1]]
                i = lo
                continue
        i += 1
    return groups


def _cuts(sizes: list[int], n: int) -> list[int]:
    """n-1 cut indexes nearest k·total/n (ties to the earlier), each group non-empty."""
    cum = [0]
    for s in sizes:
        cum.append(cum[-1] + s)
    total, cuts, prev = cum[-1], [], 0
    for k in range(1, n):
        target = k * total / n
        lo, hi = prev + 1, len(sizes) - (n - k)
        best = min(range(lo, hi + 1), key=lambda i: (abs(cum[i] - target), i))
        cuts.append(best)
        prev = best
    return cuts


def pack(
    prefix: str, atoms: list[Atom], count_tokens: Callable[[str], int], budget: int = 480
) -> list[str]:
    """Content pieces (without the prefix) such that `prefix + "\n" + piece` fits `budget`."""
    if not atoms:
        return []

    def fits(group: list[Atom]) -> bool:
        return count_tokens(prefix + "\n" + render(group)) <= budget

    if fits(atoms):
        return [render(atoms)]
    avail = budget - count_tokens(prefix + "\n")
    atoms = [piece for atom in atoms for piece in _split_oversize(atom, avail, count_tokens)]
    sizes = [count_tokens(a.text) for a in atoms]
    groups = [[a] for a in atoms]
    for n in range(max(2, math.ceil(sum(sizes) / avail)), len(atoms) + 1):
        bounds = [0, *_cuts(sizes, n), len(atoms)]
        candidate = [atoms[a:b] for a, b in zip(bounds, bounds[1:], strict=False)]
        if all(fits(g) for g in candidate):
            groups = candidate
            break
    return [render(g) for g in _absorb_short(groups, fits)]
