"""Plan UTC queries and intersect observed intervals with the requested union."""
import argparse, csv, json
from datetime import datetime, timedelta, timezone
from pathlib import Path

def utc(value):
    dt = datetime.fromisoformat(value.replace('Z','+00:00'))
    if dt.tzinfo is None:
        raise ValueError('Supply an explicit offset or Z')
    return dt.astimezone(timezone.utc)

def interval(start, end):
    a, b = utc(start), utc(end)
    if b <= a:
        raise ValueError('Expected start before end')
    return a,b

def stamp(t):
    return t.isoformat().replace('+00:00','Z')

def plan(windows, minutes):
    if minutes < 0:
        raise ValueError('Negative padding')
    delta = timedelta(minutes=minutes)
    ranges = []
    for a,b in sorted(interval(*w) for w in windows):
        if ranges and a <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0],max(b,ranges[-1][1]))
        else:
            ranges.append((a,b))
    return dict(requested=windows, ranges=[
        dict(start=stamp(a),end=stamp(b),query_from=stamp(a-delta),query_to=stamp(b+delta))
        for a,b in ranges])

def match(data, rows):
    result = []
    for row in rows:
        a,b = interval(row['start'],row['end'])
        segments = []
        for w in data['ranges']:
            l,r = interval(w['start'],w['end'])
            if max(l,a) < min(r,b):
                segments.append([stamp(max(l,a)),stamp(min(r,b))])
        if segments:
            result.append(dict(candidate=row,segments=segments,
                partial=segments != [[stamp(a),stamp(b)]]))
    return sorted(result,key=lambda x:utc(x['segments'][0][0]))

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--window',action='append',nargs=2)
    g.add_argument('--plan',type=Path)
    p.add_argument('--padding', type=int, default=10)
    p.add_argument('--candidates',type=Path)
    args = p.parse_args()
    if bool(args.plan) != bool(args.candidates):
        p.error('Use --plan and --candidates together')
    if args.window:
        result = plan(args.window,args.padding)
    else:
        with args.candidates.open(encoding='utf-8-sig',newline='') as f:
            result = match(json.loads(args.plan.read_text()),csv.DictReader(f))
    print(json.dumps(result,indent=2))
