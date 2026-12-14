"""Separate cell limits,power inequalities and finer RC extrema arithmetic."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import time
import record


def require(ok,message):
    if not ok:raise ValueError(message)


def signed_decay():
    x=F(1,100);total=term=F(1)
    for k in range(1,129):term*=(-x)/k;total+=term
    lo=total-term*x/129;scale=1<<192
    return F((lo*scale).__floor__(),scale),F((total*scale).__ceil__(),scale)


def coefficient(card,o):
    pairs=list(zip(map(F,card['cop_source_c']),map(F,card['cop_at_supply']),strict=True))
    require(pairs[0][0]<=o<=pairs[-1][0],'audit COP domain')
    for (x,y),(u,v) in zip(pairs,pairs[1:]):
        if x<=o<=u:return (y*(u-o)+v*(o-x))/(u-x)
    raise ValueError('audit interpolation')


def maximum_heat(card,o,budget):
    control=F(card['control_kw']);aux=F(card['active_aux_kw'])
    require(budget>=control,'standby budget')
    cop=coefficient(card,o);hp=F(card['hp_max_kw']);backup=F(card['backup_max_kw'])
    work=max(F(0),budget-control-aux)
    hp_used=min(hp,work*cop);backup_used=min(backup,max(F(0),work-hp_used/cop))
    flow=F(card['flow_max_kg_s'])*F(card['water_cp_kj_kg_K'])*(F(card['supply_c'])-F(card['return_c']))
    q=min(hp_used+backup_used,flow)
    consumption=control if q==0 else control+aux+min(q,hp)/cop+max(F(0),q-hp)
    require(consumption<=budget and 0<=q<=hp+backup and q<=flow,'direct heat/power inequalities')
    return q


def rounded(x,delta,m):
    z=x/delta;n,r=divmod(z.numerator,z.denominator)
    n+=2*r>=z.denominator
    return delta*max(0,min(m,n))


def error_extrema(a,b,delta,m,blind):
    require(a<=b and delta>0 and m>=0,'residual domain')
    if blind:
        q=rounded((a+b)/2,delta,m)
        return (q-b,q-a),q
    values=[rounded(x,delta,m)-x for x in [a,b]]
    lower=min(values);upper=max(values)
    first=(2*a/delta).__ceil__();last=(2*b/delta).__floor__()
    first+=first%2==0;last-=last%2==0
    if max(first,1)<=min(last,2*m-1):upper=max(upper,delta/2)
    left=(2*a/delta).__floor__()+1;left+=left%2==0
    if max(left,1)<=min(last,2*m-1):lower=min(lower,-delta/2)
    return (lower,upper),None


def forward(box,r,decay,bits):
    scale=1<<bits;values=[]
    for endpoint in box:
        for d in decay:
            # Separate integer numerator/denominator enclosure of r+(e-r)*d.
            value=r+(endpoint-r)*d
            num=value.numerator*scale;den=value.denominator
            quotient,remainder=divmod(num,den)
            values.append((quotient,quotient+bool(remainder)))
    return F(min(x[0] for x in values),scale),F(max(x[1] for x in values),scale)


def status(lo,hi,bounds):
    if lo[1]<bounds[0] or hi[0]>bounds[1]:return 'REFUTED_POLICY'
    if bounds[0]<=lo[0] and hi[1]<=bounds[1]:return 'CERTIFIED_POLICY'
    return 'UNRESOLVED_ARITHMETIC'


def reconstruct(case,forcing,card,which,quantum,coarse,fine):
    delta=F(quantum);cap=case['parent_cap_upper_kw'] if which=='capped' else '13'
    result={'case_id':case['case_id'],'profile_id':case['profile_id'],'mode':case['mode'],'epsilon_c':case['epsilon_c'],
        'parent_status':case['parent_status'],'role':which,'heat_quantum_kw':quantum,'event_cap_kw':cap,
        'quarters':0,'tape_sha256':None,'checkpoint_boxes':[],'first_refutation':None,'first_unresolved':None,
        'node_status_counts':{},'status':'PARENT_ROLE_UNAVAILABLE'}
    if cap is None:return result,0
    low=high=fl=fh=(F(0),F(0));tape=hashlib.sha256();checked=0
    counts={s:0 for s in ['CERTIFIED_POLICY','REFUTED_POLICY','UNRESOLVED_ARITHMETIC']}
    H=F(card['H_kw_K']);target=F(card['checkpoint_temperature_c']);eps=F(case['epsilon_c'])
    for raw in forcing['rows']:
        j=raw['index'];P=F(cap) if 72<=j<=79 else F(13)
        o,w,g,z=[F(raw[k]) for k in ['outdoor_c','outdoor_halfwidth_K','internal_kw','internal_halfwidth_kw']]
        hold=(H*(target-(o+w))-(g+z),H*(target-(o-w))-(g-z))
        ceiling=maximum_heat(card,o-w,P);m=(ceiling/delta).__floor__()
        blind=case['mode']=='commit_all_heat' or case['mode']=='commit_event_heat' and j in range(72,80)
        errors,fixed=error_extrema(*hold,delta,m,blind)
        low=forward(low,errors[0]/H,coarse,128);high=forward(high,errors[1]/H,coarse,128)
        fl=forward(fl,errors[0]/H,fine,192);fh=forward(fh,errors[1]/H,fine,192)
        require(low[0]<=fl[0]<=fl[1]<=low[1] and high[0]<=fh[0]<=fh[1]<=high[1],'finer extrema containment')
        limits=[F(card['temperature_min_c'])-target,F(card['temperature_max_c'])-target]
        if j+1 in card['checkpoint_indices']:limits=[max(limits[0],-eps),min(limits[1],eps)]
        s=status(low,high,limits);fs=status(fl,fh,limits)
        require(s=='UNRESOLVED_ARITHMETIC' or s==fs,'finer service status')
        counts[s]+=1;checked+=4
        row={'quarter':j,'cap_kw':P,'heat_ceiling_kw':ceiling,'lattice_max_index':m,'committed':blind,
            'hold_heat_range_kw':list(hold),'fixed_command_kw':fixed,'heat_error_range_kw':errors,
            'minimum_deviation_K':low,'maximum_deviation_K':high,'service_bounds_K':limits,'status':s}
        tape.update(record.encoded(row))
        if s=='REFUTED_POLICY' and result['first_refutation'] is None:result['first_refutation']=row
        if s=='UNRESOLVED_ARITHMETIC' and result['first_unresolved'] is None:result['first_unresolved']=row
        if j+1 in card['checkpoint_indices']:result['checkpoint_boxes'].append({'node':j+1,'minimum_deviation_K':low,'maximum_deviation_K':high,'service_bounds_K':limits,'status':s})
    result.update(quarters=192,tape_sha256=tape.hexdigest(),node_status_counts=counts,
        status='REFUTED_POLICY' if counts['REFUTED_POLICY'] else 'UNRESOLVED_ARITHMETIC' if counts['UNRESOLVED_ARITHMETIC'] else 'CERTIFIED_POLICY')
    return result,checked


def verify(report,pin,study_pin):
    began=time.monotonic();p=record.checked(pin);src=record.source()
    require(report['version']==record.VERSION and report['freeze_sha256']==pin and report['status']=='PASS','version/freeze')
    for key in ['policy','information','forcing_domain','limits']:require(report[key]==p[key],key+' changed')
    require(report['pending_finite_policy_capture']=='NOT_EXECUTED_storage_gate_unchanged','pending capture promotion')
    require(report['source_cases']==src['cases'] and report['source_study_sha256']==src['source_study_sha256'] and report['source_contract_sha256']==src['source_contract_sha256'],'complete source identity')
    coarse=tuple(map(F,report['decay_bounds']));fine=signed_decay()
    require(0<coarse[0]<=fine[0]<=fine[1]<=coarse[1]<1 and coarse[1]-coarse[0]==F(1,1<<128),'decay certificate')
    require(len(report['roles'])==p['role_queries']==576,'role denominator')
    checked=0;rows=[]
    for c in src['cases']:
        for role in p['roles']:
            for step in p['heat_quanta_kw']:
                rebuilt,n=reconstruct(c,src['profiles'][c['profile_id']],src['card'],role,step,coarse,fine)
                require(record.pack(rebuilt)==report['roles'][len(rows)],'full role/tape/witness reconstruction:'+str(len(rows)))
                rows.append(rebuilt);checked+=n
        if time.monotonic()-began>p['phase_wall_seconds']:raise ValueError('audit phase cap')
    counts={'source_contracts':72,'source_profiles':6,'role_queries':len(rows),'available_queries':sum(r['quarters']>0 for r in rows),
        'quarter_certificates':sum(r['quarters'] for r in rows),'statuses':dict(Counter(r['status'] for r in rows)),
        'positive_band_statuses':dict(Counter(r['status'] for r in rows if F(r['epsilon_c'])>0)),
        'by_quantum':{s:dict(Counter(r['status'] for r in rows if r['heat_quantum_kw']==s)) for s in p['heat_quanta_kw']}}
    require(report['counts']==counts,'summary reconstruction')
    return {'status':'PASS','version':record.VERSION,'freeze_sha256':pin,'study_sha256':study_pin,'counts':counts,
        'finer_extrema_scalar_comparisons':checked,'complete_role_stream_hashes':counts['available_queries'],
        'primary_model_or_study_imported':False,'source_data_reader_shared':True,'formal_verification':False,'limits':p['limits']}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['capture','replay']);parser.add_argument('--freeze-sha256',required=True);parser.add_argument('--study-sha256',required=True);parser.add_argument('--audit-sha256');args=parser.parse_args()
    source=record.STAGE/'results/study.json';path=record.STAGE/'results/audit.json'
    require(record.sha(source)==args.study_sha256,'external study pin')
    result=verify(record.load(source),args.freeze_sha256,args.study_sha256)
    if args.action=='capture':record.write(path,result)
    else:require(record.sha(path)==args.audit_sha256 and path.read_bytes()==record.encoded(result),'exact audit replay')
    print({'status':'PASS','audit_sha256':record.sha(path),'counts':result['counts']})
