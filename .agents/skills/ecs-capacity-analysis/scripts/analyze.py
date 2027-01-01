"""Offline descriptive analysis of the staged time series."""
import argparse, csv, json, math, statistics as st
from collections import defaultdict
from datetime import datetime
from pathlib import Path

def read(path):
    if path.is_symlink():
        raise ValueError(path)
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def num(row, key):
    v = float(row.get(key) or 'nan')
    return v if math.isfinite(v) else None

def instant(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("Missing timezone: " + s)
    return t.timestamp()

def group(rows, field):
    result = defaultdict(list)
    for row in rows:
        result[row[field]].append(row)
    return result

def ranks(xs):
    places = defaultdict(list)
    for i, v in enumerate(sorted(xs)):
        places[v].append(i)
    means = {v:st.mean(p) for v,p in places.items()}
    return [means[v] for v in xs]

def rho(pairs):
    pairs = [(a,b) for a,b in pairs if a is not None and b is not None]
    value = None
    if len(pairs) >= 3:
        a,b = map(ranks, zip(*pairs))
        if len(set(a)) > 1 and len(set(b)) > 1:
            value = round(st.correlation(a,b), 4)
    return {"n":len(pairs), "rho":value}

def correlations(rows):
    return {k:rho((num(x,'sql_p95_ms'),num(x,k)) for x in rows)
            for k in ('threadpool_queue','active_http','http_p95_ms','cpu_pct')}

def series(rows, field):
    by_id = group(rows, 'instance_prefix')
    for task in by_id.values():
        task.sort(key=lambda x:instant(x[field]))
        if len({instant(x[field]) for x in task}) != len(task):
            raise ValueError("Duplicate timestamp for one instance")
    return by_id

def inventory(root):
    if not (root/'runs.csv').exists():
        return {}
    rows = read(root/'runs.csv')
    index = {r['run']:r for r in rows}
    if len(index) != len(rows):
        raise ValueError("Duplicate run identity")
    return index

def cadence(meta, fallback):
    step = float(meta.get('step_s') or fallback)
    if not math.isfinite(step) or step <= 0:
        raise ValueError("Invalid cadence")
    return step

def analyze(root, fallback):
    runs = inventory(root)
    result = {}
    pooled = defaultdict(list)
    for f in sorted(root.glob("T*-*.csv")):
        run, kind = f.stem.split('-',1)
        if (root/'runs.csv').exists() and run not in runs:
            raise ValueError("Unknown run "+run)
        meta = runs.get(run,{})
        step = cadence(meta,fallback)
        rows = read(f)
        out = result.setdefault(run,{})
        if kind == "sql-client":
            selected = [x for x in rows if x['warmup_sample']=='1']
            cohort = meta.get('comparison_group','').strip()
            if cohort:
                pooled[cohort].extend(selected)
            tasks = series(selected,'time_utc')
            out['sql'] = {"all":correlations(selected),
                "waves":{w:correlations(d) for w,d in group(selected,'joined_wave').items()},
                "tasks":{k:correlations(d) for k,d in tasks.items()}}
            triples = []
            for d in tasks.values():
                for a,b,c in zip(d,d[1:],d[2:]):
                    if all(instant(y['time_utc'])-instant(x['time_utc'])==step
                           for x,y in [(a,b),(b,c)]):
                        triples.append((a,b,c))
            out['sql']['lags'] = {key:[rho((num(t[1],'sql_p95_ms'),num(t[j],key))
                for t in triples if all(num(x,key)!=None for x in t)) for j in range(3)]
                for key in ['threadpool_queue','active_http']}
        elif kind == 'runtime':
            out['runtime'] = {}
            for k,d in series(rows,'evaluation_utc').items():
                if d[0].get('wave_joined','') in ('','existing or departing'):
                    continue
                start = instant(d[0]['evaluation_utc'])
                def minute(i):
                    s = [x for x in d if i*60 < instant(x['evaluation_utc'])-start <= (i+1)*60]
                    summary = {"samples":len(s)}
                    for key in ['active_http','queued_items','threads','gc_pause_pct','completed_items_per_s']:
                        v = [num(x,key) for x in s if num(x,key)!=None]
                        summary[key] = st.mean(v) if v else None
                    for key in ['gc_pause_delta_ms','allocated_delta_mib','gen0_delta',
                                'gen1_delta','gen2_delta','jit_method_delta',
                                'jit_il_delta_mib','jit_reported_delta_s']:
                        v = [num(x,key) for x in s]
                        summary[key] = sum(v) if v and None not in v else None
                    return summary
                out['runtime'][k] = [minute(0),minute(1)]
        elif kind in ('metrics','connections'):
            key = 'active_latest' if kind=='metrics' else 'kestrel_active'
            ts = 'time_utc' if kind=='metrics' else 'evaluation_utc'
            tasks = series(rows,ts)
            if kind == 'metrics':
                peaks = out['observed_1m_candidates'] = {}
                for alias, d in tasks.items():
                    candidates = [r for r in d if num(r,'mvc_rps_1m') is not None]
                    if not candidates:
                        continue
                    peak = max(candidates,key=lambda r:num(r,'mvc_rps_1m'))
                    peaks[alias] = {'time_utc':peak[ts], **{k:num(peak,k) for k in
                        ('mvc_rps_1m','cpu_pct_1m','active_avg_1m','http_p95_ms_1m')}}
                skew = out['active_vs_completion_share'] = {}
                for t,d in group(rows,ts).items():
                    if len(d)<2 or any(num(x,k) is None for x in d
                                      for k in ('active_latest','mvc_rps_short')):
                        continue
                    active = sum(num(x,'active_latest') for x in d)
                    rate = sum(num(x,'mvc_rps_short') for x in d)
                    if active<=0 or rate<=0:
                        continue
                    for r in d:
                        alias = r['instance_prefix']
                        a,b = num(r,'active_latest')/active,num(r,'mvc_rps_short')/rate
                        if alias not in skew or a-b > skew[alias]['difference']:
                            skew[alias] = dict(time_utc=t,active_share=a,completion_share=b,
                                difference=a-b,observed_active=active,observed_rps=rate,
                                observed_instances=len(d))
            totals = {}
            for t,d in group(rows,ts).items():
                values = [num(x,key) for x in d]
                if all(v!=None for v in values):
                    totals[t] = sum(values)
            if totals:
                t = max(totals,key=totals.get)
                out[key+'_sampled_peak'] = [t,totals[t]]
    if (root/'events.csv').exists():
        result['events'] = []
        for e in read(root/'events.csv'):
            row = {'wave':e['wave'],'run':e.get('run')}
            for k in ('steady_utc','recovery_utc'):
                if e.get(k) and e.get('command_utc'):
                    delta = instant(e[k])-instant(e['command_utc'])
                    if delta < 0:
                        raise ValueError("Milestone before command")
                    row[k.replace('_utc','_seconds')] = delta
            result['events'].append(row)
    if pooled:
        result['pooled_sql'] = {k:correlations(v) for k,v in pooled.items()}
    return result

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('stage',type=Path)
    p.add_argument('--step',type=int,default=15)
    a = p.parse_args()
    print(json.dumps(analyze(a.stage,a.step),indent=2,allow_nan=False))
