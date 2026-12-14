"""Capture or replay the joint-forcing frontier and the targeted new roles."""

import argparse
from collections import Counter
from fractions import Fraction as Q

from joint_source import HERE, CERT, REFUSE, UNKNOWN, admit, classify, identity, need, record, single
from joint_kernel import Primary, Independent


def allocate(total,path):
    low,high = max(Q(0),total-1),min(Q(1),total)
    outdoor = {'best_outdoor':low,'equal':total/2,'worst_outdoor':high}[path]
    return outdoor,total-outdoor


def transfer(row, checkpoint, denominator, errors):
    result = []
    for j,e in enumerate(errors):
        gain,outdoor = (row['channels'][name] for name in (record.GAIN,record.OUTDOOR))
        a,b = gain['bounds'][j],outdoor['bounds'][j]
        lo,hi = a['certified_index'],b['refused_index']
        for channel,index,status in ((gain,lo,CERT),(outdoor,hi,REFUSE)):
            probe = next(x for x in channel['probes'] if x['index']==index)
            need(probe['statuses'][j]==status,'inherited threshold endpoint')
        need(a['decoder_error_K']==b['decoder_error_K']==e and lo<hi,'same decoder and proper bracket')
        total_lower,total_upper = 1+Q(lo,denominator),1+Q(hi,denominator)
        local = checkpoint['channels'][record.GAIN]['most_restrictive_upper_ratio']
        lattice_upper = 1+Q(local) if local is not None else None
        need(lattice_upper is None or total_lower<=lattice_upper,'lattice and certified lower are consistent')
        result.append({'decoder_error_K':e,'certified_sum':total_lower,'refusal_sum':total_upper,
                       'necessary_checkpoint_sum_upper':lattice_upper,
                       'equal_error_certified':total_lower/2,'equal_error_refusal':total_upper/2,
                       'equal_error_supremum_upper':min(total_upper,lattice_upper)/2 if lattice_upper is not None
                                                       else total_upper/2})
    return result


def bracket(probe,floor,ceiling):
    """Find certified and excluded grid edges while preserving unresolved points."""
    need(probe(floor)==CERT and probe(ceiling)==REFUSE,'eligible search range')
    a,b = floor,ceiling
    while b-a>1:
        m = (a+b)//2
        if probe(m)==CERT:
            a = m
        else:
            b = m
    certified = a
    a,b = certified,ceiling
    while b-a>1:
        m = (a+b)//2
        if probe(m)==REFUSE:
            b = m
        else:
            a = m
    return certified,b


def numerical(protocol, engine, forcing, old, exact):
    errors = list(map(Q,protocol['decoder_errors_K']))
    cap,step,eps = (Q(old[k]) for k in ('event_cap_kw','heat_quantum_kw','epsilon_c'))
    den = protocol['sum_grid_denominator']
    cache = {}
    modes = protocol['allocation_paths']

    def point(index,path):
        a,b = allocate(Q(index,den),path)
        key = a,b
        if key not in cache:
            outputs = [single.walk(engine,forcing,cap,step,eps,old['mode'],'joint',key,i,e)
                       for i,e in ((False,Q(0)),*((True,x) for x in errors))]
            outer,first,second = outputs
            single.nested(second,first)
            single.nested(first,outer)
            cache[key] = {'fractions':key,'statuses':[record.old.decision(inside,outer) for inside in outputs[1:]],
                          'node_series_sha256':[record.digest(s) for s in outputs],
                          'last_empty_outer':max((j for j,v in enumerate(outer) if not v),default=None)}
        return cache[key]

    comparisons = {}
    for raw in protocol['comparison_sums']:
        i = int(den*Q(raw))
        assessments = {mode:point(i,mode)['statuses'] for mode in modes}
        comparisons[raw] = assessments
    for mode,channel in (('best_outdoor',record.OUTDOOR),('worst_outdoor',record.GAIN)):
        known = exact[channel]
        observed = point(den,mode)
        need(known['statuses']==observed['statuses'] and observed['statuses']==[REFUSE]*2 and
             observed['node_series_sha256']==[v['nodes_sha256'] for v in (known['outer'],*known['inner'])],
             'single-report endpoints have identical replayed kernels')
    def ordered(status):
        return {CERT:0,UNKNOWN:1,REFUSE:2}[status]
    for assessment in comparisons.values():
        for j in range(len(errors)):
            grades = [ordered(assessment[mode][j]) for mode in modes]
            need(grades==sorted(grades),'report allocation cap order')
    local = {}
    start = point(0,'equal')['statuses']
    for mode in modes:
        local[mode] = []
        for j,e in enumerate(errors):
            def status(i):
                return point(i,mode)['statuses'][j]
            if start[j]==CERT:
                low,high = bracket(status,0,den)
                entry = {'certified_sum':Q(low,den),'refusal_sum':Q(high,den)}
            elif start[j]==REFUSE:
                entry = {'certified_sum':None,'refusal_sum':Q(0)}
            else:
                lo,hi = 0,den
                while hi-lo>1:
                    mid = (lo+hi)//2
                    if status(mid)==REFUSE:
                        hi = mid
                    else:
                        lo = mid
                entry = {'certified_sum':None,'refusal_sum':Q(hi,den)}
            local[mode].append({'decoder_error_K':e,**entry})
    for total in protocol['comparison_sums']:
        p = Q(total)
        for path in modes:
            need(0<=sum(allocate(p,path))<=2,'comparison inside report domain')
    return {'comparisons':comparisons,'threshold_brackets':local,'probes':[cache[k] for k in sorted(cache)]}


def evaluate(protocol,pin,action):
    card,profiles,baseline,exact,known,checkpoint,den = admit(protocol)
    engine = action(card,protocol['state_bits'])
    rows = []
    tally, cases = Counter(), Counter()
    samples = 0
    for (old,method,saved,donor), exact_row in zip(classify(baseline,exact),exact,strict=True):
        cases[method] += 1
        replay = None
        if method=='JOINT_NUMERIC':
            replay = numerical(protocol,engine,profiles[old['profile_id']]['rows'],old,exact_row)
            samples += len(replay['probes'])
            tally['exact_both_certificates'] += replay['comparisons']['0']['equal'].count(CERT)
            tally['exact_both_obstructions'] += replay['comparisons']['0']['equal'].count(REFUSE)
            tally['equal_quarter_error_certificates'] += replay['comparisons']['1/2']['equal'].count(CERT)
        key = identity(old)
        band = transfer(known[key],checkpoint[key],den,protocol['decoder_errors_K']) if key in known else None
        if band is not None:
            need(method=='EXACT_GAIN_CERTIFICATE_TRANSFERS','same certified prior subgroup')
            tally['transferred_thresholds'] += len(band)
            tally['transferred_checkpoint_ceilings'] += sum(x['necessary_checkpoint_sum_upper'] is not None for x in band)
        rows.append({**record.old.identity(old),'method':method,'statuses_for_all_allocations_through_sum_one':saved,
                     'refusal_donor':donor,'numeric':replay,'joint_thresholds':band})
    need(len(rows)==protocol['source_roles'] and cases['JOINT_NUMERIC']==protocol['remaining_numeric_roles']
         and tally['transferred_thresholds']==2*protocol['transferred_threshold_roles'],'entire declared matrix')
    return {'status':'PASS','version':protocol['version'],'freeze_sha256':pin,'counts':{
        'source_roles':len(rows),'method_counts':dict(cases),'joint_numeric_probes':samples,**dict(tally)},
        'rows':rows,'physical_validation':False,'new_measurements':0,'operating_authority':'none'}


def compare(path,value,first):
    if first:
        record.write(path,value)
    else:
        need(record.encoded(value)==path.read_bytes(),f'exact replay {path.name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('capture','replay'))
    parser.add_argument('--freeze-sha256',required=True)
    args = parser.parse_args()
    path = HERE/'freeze.json'
    need(record.sha(path)==args.freeze_sha256,'externally pinned run')
    frozen,p = (record.load(HERE/f'{k}.json') for k in ('freeze','protocol'))
    need(frozen['version']==p['version'] and frozen['before_first_complete_matrix'] and
         frozen['source_files_sha256']==p['source_files_sha256'],'same registered design')
    for name,digest in frozen['files_sha256'].items():
        record.bound(HERE,name,digest)
    first = args.mode=='capture'
    out = HERE/'results'
    if first:
        out.mkdir()
        compare(out/'first-attempt.json',{'freeze_sha256':args.freeze_sha256,'exclusive':True},True)
    observed = evaluate(p,args.freeze_sha256,Primary)
    compare(out/'study.json',observed,first)
    independent = evaluate(p,args.freeze_sha256,Independent)
    need(record.encoded(observed)==record.encoded(independent),'independent complete matrix and interval series')
    audit = {'status':'PASS','freeze_sha256':args.freeze_sha256,'counts':observed['counts'],
             'independent_node_series_match':True,'independent_node_series':3*observed['counts']['joint_numeric_probes'],
             'study_sha256':record.sha(out/'study.json')}
    compare(out/'audit.json',audit,first)
    print(record.encoded({'status':'PASS','counts':observed['counts'],'scientific_sha256':
                          {name:record.sha(out/f'{name}.json') for name in ('study','audit')}}).decode(),end='')


if __name__=='__main__':
    main()
