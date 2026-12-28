"""Run the two noisy-report levels over every matched source role."""
from collections import Counter
from fractions import Fraction as Q
import json

import record


def signal_for(mode,j,signal):
    return signal if mode == 'commit_all_heat' or mode == 'commit_event_heat' and 72 <= j < 80 else None


def walk(engine,forcing,cap,step,eps,mode,signal,r,inner,error):
    nodes = [None]*193
    nodes[-1] = engine.restrict([engine.domain],eps,192,inner)
    for j in range(191,-1,-1):
        cap_now = cap if 72 <= j < 80 else Q(13)
        current = engine.state(nodes[j+1],forcing[j],cap_now,step,signal_for(mode,j,signal),r,inner,error)
        nodes[j] = engine.restrict(current,eps,j,inner)
    return nodes


def subset(left,right):
    at = 0
    for lo,hi in left:
        while at < len(right) and right[at][1] < lo:
            at += 1
        if at == len(right) or not right[at][0] <= lo <= hi <= right[at][1]:
            return False
    return True


def nested(small,large):
    record.need(all(subset(a,b) for a,b in zip(small,large,strict=True)),'all-node information nesting')


def rationals(windows):
    return [tuple(map(Q,pair)) for pair in windows]


def source_series(proof):
    record.need(proof['status'] == 'COMPLETE' and len(proof['nodes']) == 193,'complete no-reveal anchor')
    return [rationals(v) for v in proof['nodes']]


def role(engine,profiles,old,exact,p,limit):
    forcing = profiles[old['profile_id']]['rows']
    relevant = [j for j,x in enumerate(forcing) if Q(x['outdoor_halfwidth_K']) and signal_for(old['mode'],j,True)]
    if old['event_cap_kw'] is None:
        method = 'UNAVAILABLE_PARENT_CAP'
    elif old['exact_recovery'] is not None:
        method = 'REUSED_EXACT_RECOVERY'
    else:
        method = 'NUMERIC_BOTH_CHANNELS' if relevant else 'REUSED_IDENTICAL_INFORMATION'
    record.need(method == exact['method'],'same informative-quarter and role admission')
    channels = p['signal_orders']
    key = {**record.old.identity(old),'source_exact_row_sha256':record.digest(exact),
           'old_statuses':exact['old_statuses'],'exact_statuses':{n:exact[n]['statuses'] for n in channels},
           'method':method}
    levels = []
    if method != 'NUMERIC_BOTH_CHANNELS':
        for fraction in p['forcing_error_fractions_of_halfwidth']:
            levels.append({'fraction':fraction,'complete':True,'strict_outer_nodes':0,
                           'channels':{n:{'statuses':exact[n]['statuses'],'inner':None,'outer':None} for n in channels}})
        return {**key,'levels':levels}
    baseline = [source_series(old['outer']),*[source_series(b['proof']) for b in old['inner']]]
    cap,step,eps = (Q(old[k]) for k in ('event_cap_kw','heat_quantum_kw','epsilon_c'))
    errors = [(False,Q(0)),*((True,Q(e)) for e in p['decoder_errors_K'])]
    smaller_noise = None
    for fraction in p['forcing_error_fractions_of_halfwidth']:
        try:
            nodes = {n:[walk(engine,forcing,cap,step,eps,old['mode'],n,Q(fraction),i,e) for i,e in errors]
                     for n in channels}
        except limit as exc:
            levels.append({'fraction':fraction,'complete':False,'strict_outer_nodes':None,'reason':str(exc),
                           'channels':{n:{'statuses':['UNRESOLVED_RESOURCE']*2,'inner':None,'outer':None} for n in channels}})
            continue
        gain,outdoor = nodes[record.GAIN],nodes[record.OUTDOOR]
        for base,p1,p2 in zip(baseline,gain,outdoor,strict=True):
            nested(base,p1)
            nested(p1,p2)
        result = {}
        for n,(outer,first,second) in nodes.items():
            nested(second,first)
            nested(first,outer)
            if smaller_noise:
                for a,b in zip(nodes[n],smaller_noise[n],strict=True):
                    nested(a,b)
            exact_summary = exact[n]
            for found,known in zip((outer,first,second),[exact_summary['outer'],*exact_summary['inner']],strict=True):
                record.need(subset(found[0],rationals(known['initial_intervals_K'])),'exact-report initial enclosure')
            statuses = [record.old.decision(branch,outer) for branch in (first,second)]
            for old_status,new,sharp in zip(exact['old_statuses'],statuses,exact_summary['statuses'],strict=True):
                record.need((old_status != record.CERT or new == record.CERT) and
                            (sharp != record.REFUSE or new == record.REFUSE),'source verdict implications')
            result[n] = {'statuses':statuses,'outer':record.old.node_series(outer),
                         'inner':[record.old.node_series(b) for b in (first,second)]}
        smaller_noise = nodes
        levels.append({'fraction':fraction,'complete':True,'strict_outer_nodes':sum(a!=b for a,b in zip(
                       gain[0],outdoor[0],strict=True)),'channels':result})
    return {**key,'levels':levels}


def summary(rows,p):
    tally = {}
    for i,r in enumerate(p['forcing_error_fractions_of_halfwidth']):
        for signal in p['signal_orders']:
            for cap in p['cap_roles']:
                group = [v for v in rows if v['role'] == cap]
                for j,e in enumerate(p['decoder_errors_K']):
                    selected = [v['levels'][i]['channels'][signal]['statuses'][j] for v in group]
                    tally[f'{r}:{signal}:{cap}:{e}'] = {
                        'statuses':dict(Counter(selected)),
                        'new_over_hidden':sum(new == record.CERT and a['old_statuses'][j] != record.CERT
                                              for a,new in zip(group,selected,strict=True)),
                        'lost_vs_exact':sum(new != record.CERT and a['exact_statuses'][signal][j] == record.CERT
                                            for a,new in zip(group,selected,strict=True))}
    levels = [v for r in rows for v in r['levels'] if r['method'] == 'NUMERIC_BOTH_CHANNELS']
    completed = sum(v['complete'] for v in levels)
    return {'roles':len(rows),'decisions':len(rows)*len(p['forcing_error_fractions_of_halfwidth'])*4,
            'numeric_roles':sum(r['method'] == 'NUMERIC_BOTH_CHANNELS' for r in rows),
            'complete_numeric_levels':completed,'resource_refusals':len(levels)-completed,
            'numeric_node_sets':completed*193*6,
            'levels_with_strict_outdoor_outer_nodes':sum(bool(v['strict_outer_nodes']) for v in levels),'tally':tally}


def run(pin,p,engine_class,limit):
    exact,card,profiles,prior = record.source(p)
    engine = engine_class(card,p['state_bits'])
    rows = []
    for old,new in zip(prior,exact['rows'],strict=True):
        rows.append(role(engine,profiles,old,new,p,limit))
        if len(rows)%72 == 0:
            print(json.dumps({'source_roles_evaluated':len(rows)}),flush=True)
    halfspan = Q(1,5)
    gamma = engine.coeff['gamma']
    return {'status':'PASS','version':record.VERSION,'freeze_sha256':pin,'parent_pins':record.PINS,
            'rows':rows,'counts':summary(rows,p),'limits':p['limits'],'units':p['units'],
            'necessary_checkpoint_halfwidth_K':{r:[g*(1+Q(r))*halfspan for g in gamma]
                for r in ['0',*p['forcing_error_fractions_of_halfwidth'],'1']},
            'physical_validation':False,'new_measurements':0,'operating_authority':'none'}
