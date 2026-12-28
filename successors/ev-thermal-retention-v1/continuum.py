"""Exact continuous closing and sound daily peak region certificates."""

from fractions import Fraction as Q
from functools import cache
from itertools import pairwise, zip_longest
from math import comb, lcm


def polynomial(items):
    end = len(items)
    while end and not items[end - 1]:
        end -= 1
    return tuple(items[:end])


def diff(left, right, opening=Q(0)):
    if opening:
        left = [v-opening for v in left]
        right = [v-opening for v in right]
    return polynomial([x-y for x,y in zip_longest(reversed(left), reversed(right), fillvalue=Q(0))])


def value(coefficients, a):
    total = Q(0)
    for v in reversed(coefficients):
        total = v + a*total
    return total


@cache
def ratios(n):
    b = [comb(n,k) for k in range(n+1)]
    unit = lcm(*b)
    return [tuple(comb(i,k)*(unit//b[k]) for k in range(i+1)) for i in range(n+1)]


def controls(coefficients):
    terms = tuple(map(Q,coefficients))
    unit = lcm(*(x.denominator for x in terms))
    ints = [int(x*unit) for x in terms]
    return tuple(sum(a*b for a,b in zip(ints,row)) for row in ratios(len(terms)-1))


def halfway(points):
    n = len(points) - 1
    first, end = [points[0] << n], [points[-1] << n]
    for k in range(n-1,-1,-1):
        points = tuple(x+y for x,y in pairwise(points))
        first.append(points[0] << k)
        end.append(points[-1] << k)
    return tuple(first), tuple(reversed(end))


def closing(base, scheduled, depth):
    terms = diff(scheduled,base)
    if not terms:
        return {"status":"certified","cells":[(0,0)]}
    pending = [(0,0,controls(terms))]
    leaves = []
    while pending:
        i,d,b = pending.pop()
        if max(b) <= 0:
            leaves.append((i,d))
            continue
        for a in (Q(i,2**d),Q(2*i+1,2**(d+1)),Q(i+1,2**d)):
            if a < 1:
                delta=(1-a)*value(terms,a)
                if delta > 0:
                    return {"status":"refuted","retention":a,"delta_kW2":delta}
        if d == depth:
            return {"status":"unresolved","cell":(i,d)}
        left,right=halfway(b)
        pending.extend(((2*i+1,d+1,right),(2*i,d+1,left)))
    return {"status":"certified","cells":leaves}


def interval_lower(poly, lo, hi):
    v,w=Q(0),Q(0)
    for c in reversed(poly):
        v,w = c+v*(lo if v >= 0 else hi), c+w*(hi if w >= 0 else lo)
    return v


def lines(loads, n, a):
    b=Q(0)
    slope=Q(1)
    terms=[]
    for t in range(len(loads)+1):
        if t >= n:
            terms.append((slope,b))
        if t < len(loads):
            slope *= a
            b = a*b + (1-a)*loads[t]
    return terms


def separation(base, moved, n, ceiling, a, upper):
    left,right=lines(base,n,a),lines(moved,n,a)
    x = sorted({Q(0),ceiling,*(s for s,_,_ in upper(left) if s is not None and 0 < s < ceiling)})
    for z in x:
        b=max(m*z+c for m,c in left)
        v=max(m*z+c for m,c in right)
        if v > b:
            return x, {"status":"refuted","retention":a,"opening_kW2":z,"delta_kW2":v-b}
    return x,None


def peak(base,moved,n,ceiling,depth,upper):
    if base == moved:
        return {"status":"identical"}
    for a in (Q(0),Q(1,8),Q(3,8),Q(5,8),Q(7,8),Q(15,16),Q(31,32),Q(127,128)):
        _, witness = separation(base,moved,n,ceiling,a,upper)
        if witness:
            return witness
    terms=[diff(base[:h],moved[:h]) for h in range(n,len(base)+1)]
    queue=[(0,0)]
    leaves=[]
    undecided=[]
    while queue:
        cell,d=queue.pop()
        l,r=Q(cell,2**d),Q(cell+1,2**d)
        mid=(l+r)/2
        openings,witness=separation(base,moved,n,ceiling,mid,upper)
        if witness:
            return witness
        reference=lines(base,n,mid)
        strips=[]
        for lo,hi in pairwise(openings) if len(openings)>1 else [(openings[0],openings[0])]:
            z=(lo+hi)/2
            order=sorted(range(25),key=lambda j:reference[j][0]*z+reference[j][1],reverse=True)
            assigned=[]
            for j in range(25):
                if interval_lower(terms[j],l,r) >= 0:
                    assigned.append(j)
                    continue
                h = next((h for h in order if h!=j and all(
                    interval_lower(diff(base[:n+h],moved[:n+j], edge),l,r)>=0
                    for edge in (lo,hi))),None)
                if h is None:
                    break
                assigned.append(h)
            if len(assigned)!=25:
                break
            strips.append({"opening_kW2":(lo,hi),"baseline_hours":assigned})
        if len(strips)==max(1,len(openings)-1):
            leaves.append({"cell":(cell,d),"strips":strips})
        elif d==depth:
            undecided.append((cell,d))
        else:
            queue.extend(((2*cell+1,d+1),(2*cell,d+1)))
    if undecided:
        return {"status":"unresolved","first_unresolved_cell":undecided[0],"unresolved_cells":len(undecided)}
    return {"status":"certified","cover":leaves}
