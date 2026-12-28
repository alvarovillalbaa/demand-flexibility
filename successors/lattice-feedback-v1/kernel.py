"""Closed-union lattice predecessors with the source information order."""
from fractions import Fraction as Q


class ResourceLimit(ArithmeticError):
    pass


def union(intervals, maximum=65536):
    result = []
    converted = ((Q(lo), Q(hi)) for lo, hi in intervals)
    for lo, hi in sorted((lo, hi) for lo, hi in converted if lo <= hi):
        if result and lo <= result[-1][1]:
            result[-1] = (result[-1][0], max(hi, result[-1][1]))
        else:
            result.append((lo, hi))
    if len(result) > maximum:
        raise ResourceLimit('kernel component limit')
    return result


def intersect(left, right):
    result, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        lo, hi = max(left[i][0], right[j][0]), min(left[i][1], right[j][1])
        if lo <= hi:
            result.append((lo, hi))
        if left[i][1] < right[j][1]:
            i += 1
        else:
            j += 1
    return union(result)


def erode_shifts(intervals, lo, hi):
    """All z such that z-x is in the closed union for every x in [lo,hi]."""
    if lo > hi:
        raise ValueError('ordered shift interval required')
    return union((a+hi, b+lo) for a, b in intervals)


def translate_commands(intervals, step, maximum_index, limit=1000000):
    if step <= 0 or type(maximum_index) is not int or maximum_index < 0:
        raise ValueError('positive lattice and nonnegative integer maximum required')
    rows, count = [], 0
    for lo, hi in intervals:
        if hi-lo >= step:
            count += 1
            rows.append((lo-maximum_index*step, hi))
        else:
            count += maximum_index+1
            if count > limit:
                raise ResourceLimit('translated interval limit')
            rows.extend((lo-k*step, hi-k*step) for k in range(maximum_index+1))
    return union(rows)


def cop(card, outdoor):
    xs, ys = [list(map(Q, card[key])) for key in ['cop_source_c', 'cop_at_supply']]
    if not xs[0] <= outdoor <= xs[-1]:
        raise ValueError('outdoor outside COP map')
    for i in range(len(xs)-1):
        if outdoor <= xs[i+1]:
            return ys[i]+(outdoor-xs[i])*(ys[i+1]-ys[i])/(xs[i+1]-xs[i])
    raise AssertionError('COP segment missing')


def physical_heat_limit(card, outdoor, cap):
    cap = Q(cap)
    controls, active, hp, backup = [Q(card[key]) for key in ['control_kw', 'active_aux_kw', 'hp_max_kw', 'backup_max_kw']]
    if cap < controls:
        raise ValueError('cap below controls-only demand')
    available = cap-controls-active
    if available <= 0:
        return Q(0)
    c = cop(card, outdoor)
    heat = available*c if available <= hp/c else hp+available-hp/c
    flow = Q(card['flow_max_kg_s'])*Q(card['water_cp_kj_kg_K'])*(Q(card['supply_c'])-Q(card['return_c']))
    return min(heat, hp+backup, flow)


def electrical_power(card, outdoor, heat):
    if heat < 0:
        raise ValueError('negative heat is not an action')
    controls, active, hp = [Q(card[key]) for key in ['control_kw', 'active_aux_kw', 'hp_max_kw']]
    return controls if heat == 0 else controls+active+min(heat, hp)/cop(card, outdoor)+max(Q(0), heat-hp)


def outdoor_threshold(card, heat, cap):
    """Smallest outdoor point admitting a positive heat command, or None."""
    hp = Q(card['hp_max_kw'])
    budget = Q(cap)-Q(card['control_kw'])-Q(card['active_aux_kw'])-max(Q(0), heat-hp)
    if heat <= 0:
        raise ValueError('positive heat required')
    flow = Q(card['flow_max_kg_s'])*Q(card['water_cp_kj_kg_K'])*(Q(card['supply_c'])-Q(card['return_c']))
    if budget <= 0 or heat > hp+Q(card['backup_max_kw']) or heat > flow:
        return None
    required = min(heat, hp)/budget
    xs, ys = [list(map(Q, card[key])) for key in ['cop_source_c', 'cop_at_supply']]
    if required <= ys[0]:
        return xs[0]
    for i in range(len(xs)-1):
        if ys[i] < required <= ys[i+1]:
            return xs[i]+(required-ys[i])*(xs[i+1]-xs[i])/(ys[i+1]-ys[i])
    return None


def outdoor_regions(card, row, cap, step):
    center, half = Q(row['outdoor_c']), Q(row['outdoor_halfwidth_K'])
    lo, hi = center-half, center+half
    low_index = (physical_heat_limit(card, lo, cap)/step).__floor__()
    high_index = (physical_heat_limit(card, hi, cap)/step).__floor__()
    if lo == hi:
        return [(lo, hi, low_index)]
    regions, left, index = [], lo, low_index
    for k in range(low_index+1, high_index+1):
        threshold = outdoor_threshold(card, k*step, cap)
        assert threshold is not None and left <= threshold <= hi
        if left < threshold:
            regions.append((left, threshold, index))
        left, index = threshold, k
    if left < hi:
        regions.append((left, hi, index))
    assert regions
    return regions


def hold_range(card, row, outdoor_lo, outdoor_hi):
    H, target = Q(card['H_kw_K']), Q(card['checkpoint_temperature_c'])
    gain, half = Q(row['internal_kw']), Q(row['internal_halfwidth_kw'])
    return H*(target-outdoor_hi)-gain-half, H*(target-outdoor_lo)-gain+half


def predecessor_heat_coordinate(target, card, row, cap, step, committed, limit=1000000):
    """Exact predecessor in z=nu*state for a fixed scaled target union."""
    if not target:
        return [], {'connected_shortcut': False, 'outdoor_regions': 0}
    outdoor, half = Q(row['outdoor_c']), Q(row['outdoor_halfwidth_K'])
    lo, hi = outdoor-half, outdoor+half
    qlo, qhi = hold_range(card, row, lo, hi)
    cold_index = (physical_heat_limit(card, lo, cap)/step).__floor__()
    if committed:
        return translate_commands(erode_shifts(target, qlo, qhi), step, cold_index, limit), {
            'connected_shortcut': False, 'outdoor_regions': 1}
    cold = translate_commands(target, step, cold_index, limit)
    if len(cold) == 1:
        return erode_shifts(cold, qlo, qhi), {'connected_shortcut': True, 'outdoor_regions': 1}
    result, regions = None, outdoor_regions(card, row, cap, step)
    for left, right, index in regions:
        rlo, rhi = hold_range(card, row, left, right)
        current = erode_shifts(translate_commands(target, step, index, limit), rlo, rhi)
        result = current if result is None else intersect(result, current)
        if not result:
            break
    return result, {'connected_shortcut': False, 'outdoor_regions': len(regions)}


def rounded(intervals, bits, inward):
    scale = 1 << bits
    if inward:
        return union((Q((lo*scale).__ceil__(), scale), Q((hi*scale).__floor__(), scale)) for lo, hi in intervals)
    return union((Q((lo*scale).__floor__(), scale), Q((hi*scale).__ceil__(), scale)) for lo, hi in intervals)


def coefficients(decay, H):
    lo, hi = decay
    if not 0 < lo <= hi < 1 or H <= 0:
        raise ValueError('positive stable RC coefficients required')
    gamma = ((1-hi)/H, (1-lo)/H)
    nu = (lo*H/(1-lo), hi*H/(1-hi))
    return {'decay': decay, 'gamma': gamma, 'nu': nu, 'nu_mid': sum(nu)/2}


def scaled_target(intervals, gamma, inner, margin=Q(0)):
    result = []
    for lo, hi in intervals:
        lows, highs = [lo/g for g in gamma], [hi/g for g in gamma]
        result.append((max(lows)+margin, min(highs)-margin) if inner else (min(lows), max(highs)))
    return union(result)


def state_predecessor(target, coeff, card, row, cap, step, committed, inner, decoder_error, bits):
    if decoder_error < 0:
        raise ValueError('nonnegative decoder error required')
    nlo, nhi = coeff['nu']
    midpoint = coeff['nu_mid']
    domain = [Q(card[key])-Q(card['checkpoint_temperature_c']) for key in ['temperature_min_c', 'temperature_max_c']]
    margin = (nhi-nlo)/2*max(map(abs, domain))+midpoint*decoder_error if inner else Q(0)
    scaled = scaled_target(target, coeff['gamma'], inner, margin)
    heat_set, stats = predecessor_heat_coordinate(scaled, card, row, cap, step, committed)
    if inner:
        states = erode_shifts([(lo/midpoint, hi/midpoint) for lo, hi in heat_set], -decoder_error, decoder_error)
    else:
        states = union((min(lo/nlo, lo/nhi), max(hi/nlo, hi/nhi)) for lo, hi in heat_set)
    states = intersect(states, [tuple(domain)])
    return rounded(states, bits, inner), stats


def decay(bits=128):
    x, total, term = Q(1, 100), Q(1), Q(1)
    for n in range(1, 65):
        term *= x/n
        total += term
    tail = term*x/65/(1-x/66)
    scale = 1 << bits
    return Q((scale/(total+tail)).__floor__(), scale), Q((scale/total).__ceil__(), scale)


def committed_at(mode, quarter):
    if mode not in ['observe_current', 'commit_event_heat', 'commit_all_heat']:
        raise ValueError('unknown source information mode')
    return mode == 'commit_all_heat' or mode == 'commit_event_heat' and 72 <= quarter < 80


def service(card, epsilon, node):
    target = Q(card['checkpoint_temperature_c'])
    bounds = (Q(card['temperature_min_c'])-target, Q(card['temperature_max_c'])-target)
    if node in card['checkpoint_indices']:
        bounds = max(bounds[0], -epsilon), min(bounds[1], epsilon)
    return [bounds]


def synthesize(case, forcing, card, cap, step, decoder_error, inner, bits=128, decay_interval=None):
    """Return all closed node sets; no trajectory or energy execution occurs."""
    coeff = coefficients(decay(bits) if decay_interval is None else decay_interval, Q(card['H_kw_K']))
    epsilon, count = Q(case['epsilon_c']), len(forcing['rows'])
    nodes = [None]*(count+1)
    current = rounded(service(card, epsilon, count), bits, inner)
    nodes[count] = current
    operations = []
    try:
        for j in range(count-1, -1, -1):
            row = forcing['rows'][j]
            assert row['index'] == j
            committed = committed_at(case['mode'], j)
            P = cap if 72 <= j < 80 else Q(13)
            current, stats = state_predecessor(current, coeff, card, row, P, step, committed,
                                               inner, decoder_error if inner else Q(0), bits)
            current = rounded(intersect(current, service(card, epsilon, j)), bits, inner)
            nodes[j] = current
            operations.append({'quarter': j, 'committed': committed, 'cap_kw': P, **stats})
    except ResourceLimit as exc:
        return {'status': 'UNRESOLVED_RESOURCE', 'reason': str(exc), 'nodes': nodes,
                'operations': operations, 'coefficients': coeff}
    return {'status': 'COMPLETE', 'nodes': nodes, 'operations': operations, 'coefficients': coeff}


def select_reported_heat(next_kernel, coeff, card, row, cap, step, decoder_error, report,
                         committed, observed=None):
    """Select a hypothetical grid command using permitted current inputs only."""
    if decoder_error < 0 or step <= 0:
        raise ValueError('decoder/lattice domain')
    target = Q(card['checkpoint_temperature_c'])
    domain = [Q(card[key])-target for key in ['temperature_min_c', 'temperature_max_c']]
    report = Q(report)
    if not domain[0]-decoder_error <= report <= domain[1]+decoder_error:
        raise ValueError('reported state outside admissible range')
    cold = Q(row['outdoor_c'])-Q(row['outdoor_halfwidth_K'])
    warm = Q(row['outdoor_c'])+Q(row['outdoor_halfwidth_K'])
    if committed:
        if observed is not None:
            raise ValueError('committed selector refuses current forcing')
        outdoor = cold
        qlo, qhi = hold_range(card, row, cold, warm)
    else:
        if observed is None or set(observed) != {'outdoor_c', 'internal_kw'}:
            raise ValueError('observed selector requires current forcing only')
        outdoor, gain = Q(observed['outdoor_c']), Q(observed['internal_kw'])
        gain_center, gain_half = Q(row['internal_kw']), Q(row['internal_halfwidth_kw'])
        if not cold <= outdoor <= warm or not gain_center-gain_half <= gain <= gain_center+gain_half:
            raise ValueError('forcing outside declared rectangle')
        qlo = qhi = Q(card['H_kw_K'])*(target-outdoor)-gain
    nlo, nhi = coeff['nu']
    midpoint = coeff['nu_mid']
    margin = (nhi-nlo)/2*max(map(abs, domain))+midpoint*decoder_error
    scaled = scaled_target(next_kernel, coeff['gamma'], True, margin)
    maximum = (physical_heat_limit(card, outdoor, cap)/step).__floor__()
    for component, (lo, hi) in enumerate(scaled):
        first = max(0, ((lo-midpoint*report+qhi)/step).__ceil__())
        last = min(maximum, ((hi-midpoint*report+qlo)/step).__floor__())
        if first <= last:
            return {'heat_kw': first*step, 'index': first, 'target_component': component}
    raise ValueError('no certified finite lattice command for this report')
