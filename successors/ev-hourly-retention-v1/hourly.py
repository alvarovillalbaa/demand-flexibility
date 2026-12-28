"""Exact maximum state difference for paired hourly retention."""

def heat_difference(recorded, direction, fraction):
    return [(power + fraction * shift)**2 - power**2
            for power, shift in zip(recorded, direction, strict=True)]


def advance(opening, heat, limits):
    """Return attained closing, whether all states were safe, and endpoint bits."""
    lower, upper = limits
    current = opening
    nonpositive = opening <= 0
    choices = []
    for delta in heat:
        use_upper = current >= delta
        coefficient = upper if use_upper else lower
        current = coefficient * current + (1 - coefficient) * delta
        nonpositive = nonpositive and current <= 0
        choices.append("1" if use_upper else "0")
    return current, nonpositive, "".join(choices)


def largest_passing(limit, accepts):
    low, high = 0, limit
    while low < high:
        middle = (low + high + 1) // 2
        if accepts(middle):
            low = middle
        else:
            high = middle - 1
    return low
