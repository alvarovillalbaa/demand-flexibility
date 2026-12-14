"""Exact periodic peak comparisons over a continuous retention range."""

from fractions import Fraction as Q
from math import comb, lcm


def losses(power):
    squared = tuple(p * p for p in power)
    return tuple(tuple(squared[(end - offset) % len(squared)] for offset in range(len(squared)))
                 for end in range(len(squared)))


def horner(poly, rate):
    y = Q(0)
    for coefficient in reversed(poly):
        y = coefficient + rate * y
    return y


def peak(rows, retention):
    divisor = sum(retention ** j for j in range(len(rows[0])))
    return max(horner(row, retention) for row in rows) / divisor


def bernstein(rows, scale):
    n = len(rows[0]) - 1
    reduce = [comb(n, j) for j in range(n + 1)]
    normalizer = lcm(*reduce)
    return tuple(tuple(sum(int(q * scale) * comb(i, j) * (normalizer // reduce[j])
                           for j, q in enumerate(poly[:i + 1])) for i in range(n + 1)) for poly in rows)


def bisect(row):
    n = len(row) - 1
    left = [row[0] << n]
    right = [row[-1] << n]
    for power in range(n - 1, -1, -1):
        row = tuple(a + b for a, b in zip(row, row[1:]))
        left.append(row[0] << power)
        right.append(row[-1] << power)
    return tuple(left), tuple(reversed(right))


def dominates(witness, others, strict):
    for row in others:
        if any(x < y for x, y in zip(witness, row, strict=True)) or (strict and witness == row):
            return False
    return True


def anchors(rows):
    w = [comb(len(rows[0]) - 1, i) for i in range(len(rows[0]))]
    return dict.fromkeys((max(range(len(rows)), key=lambda j: rows[j][0]),
                          max(range(len(rows)), key=lambda j: rows[j][-1]),
                          max(range(len(rows)), key=lambda j: sum(a * b for a, b in zip(w, rows[j], strict=True)))))


def signs(reference, candidate, maximum_depth):
    scale = lcm(*(x.denominator for p in (*reference, *candidate) for x in p))
    queue = [(0, 0, bernstein(reference, scale), bernstein(candidate, scale))]
    leaves = []
    while queue:
        index, depth, old, new = queue.pop()
        outcome = None
        if set(old) == set(new):
            outcome = {"sign": "equal_set"}
        else:
            for i in anchors(old):
                if dominates(old[i], new, strict=True):
                    outcome = {"sign": "lower", "witness_hour": i}
                    break
                if old[i] in new and dominates(old[i], (*old, *new), strict=False):
                    outcome = {"sign": "equal_witness", "witness_hour": i}
                    break
            if outcome is None:
                for j in anchors(new):
                    if dominates(new[j], old, strict=True):
                        outcome = {"sign": "higher", "witness_hour": j}
                        break
        if outcome is None and depth < maximum_depth:
            old_left, old_right = zip(*(bisect(p) for p in old), strict=True)
            new_left, new_right = zip(*(bisect(p) for p in new), strict=True)
            queue.append((index * 2 + 1, depth + 1, old_right, new_right))
            queue.append((index * 2, depth + 1, old_left, new_left))
        else:
            leaves.append({"index": index, "depth": depth, **(outcome or {"sign": "unresolved"})})
    return leaves
