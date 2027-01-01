"""Render the skill's restricted Markdown format without network dependencies."""
import argparse, base64, html, re, shutil, struct, zipfile
from pathlib import Path
from analyze import read, num, group, instant, inventory, cadence

esc = html.escape
def inline(s):
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>',esc(s))
    return re.sub(r'\[([^]]+)\]\((https://[^\s)]+)\)',r'<a href="\2">\1</a>',s)

def plot(root,run,task):
    step = cadence(inventory(root).get(run,{}),fallback)
    name = run+('-sql-client.csv' if task else '-metrics.csv')
    rows = read(root/name)
    if task:
        rows = [r for r in rows if r['instance_prefix']==task and r['warmup_sample']=='1']
        fields = ['http_p95_ms','sql_p95_ms','threadpool_queue','active_http']
    else:
        fields = ['observed_mvc_rps','active_latest','fleet_http_p95_ms_short']
    points = []
    for t,rs in sorted(group(rows,'time_utc').items(),key=lambda p:instant(p[0])):
        vals = {}
        for k in fields:
            vs = [num(r,'mvc_rps_short' if k=='observed_mvc_rps' else k) for r in rs]
            if k.startswith('fleet_'):
                vals[k]=next((v for v in vs if v!=None),None)
            elif None not in vs:
                vals[k]=sum(vs)
        points.append((instant(t),t,vals))
    if len(points)<2:
        raise ValueError("Insufficient chart data: "+name+" "+str(task))
    start,end = points[0][0],points[-1][0]
    title = run+' · '+(task+' · early observations' if task else 'observed fleet')
    pieces = [f'<figure><b>{esc(title)}</b><svg viewBox="0 0 960 {112*len(fields)+40}"><g fill="#163049" font-size="13">']
    for j,(k,color) in enumerate(zip(fields,['#1c5894','#008075','#b34443','#763aa3'])):
        mx = max([1]+[d[k] for _,_,d in points if d.get(k)!=None])
        y = 110*(j+1)
        pieces.append(f'<text x="4" y="{y-85}">{k} · 0–{mx:.1f}</text><path d="M55 {y}h850" stroke="#899cac"/>')
        prev = None
        for ts,t,d in points:
            if d.get(k)==None:
                prev = None
                continue
            x = 55+850*(ts-start)/(end-start)
            v = y-73*d[k]/mx
            if prev and ts-prev[0] <= 1.5*step:
                pieces.append(f'<path d="M{prev[1]} {prev[2]}L{x} {v}" stroke="{color}" stroke-width="2"/>')
            pieces.append(f'<circle cx="{x}" cy="{v}" r="3" fill="{color}"><title>{esc(t)} · {d[k]:.2f}</title></circle>')
            prev = ts,x,v
    for x,t in [(55,points[0][1]),(905,points[-1][1])]:
        pieces.append(f'<text x="{x}" text-anchor="middle" y="{y+25}">{esc(t[11:19])}</text>')
    pieces.append('</g></svg><figcaption>UTC · Observed samples only. Missing intervals may reflect startup or telemetry gaps. Hover for values.</figcaption></figure>')
    return ''.join(pieces),name

def build(root,out):
    template=(Path(__file__).resolve().parents[1]/'assets/report.html').read_text()
    text=(root/'report.md').read_text()
    nav,body,md,images=[],[],[],set()
    title=''
    for block in re.split(r'\n\s*\n',text.strip()):
        marker=re.fullmatch(r'\{\{(chart|task):(T\d+)(?::([\w-]+))?\}\}',block)
        img=re.fullmatch(r'!\[(.*?)\]\(([\w.-]+\.png)\)',block)
        if marker:
            kind,run,task=marker.groups()
            if (kind=='task')!=bool(task):raise ValueError(block)
            chart,name=plot(root,run,task)
            body.append(chart)
            md.append(f'[{run} {task or "fleet"} chart data]({name})')
            continue
        md.append(block)
        if img:
            alt,file=img.groups()
            path=root/file
            if path.is_symlink():raise ValueError(file)
            data=path.read_bytes()
            if not data.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError(file)
            w,h=struct.unpack('>II',data[16:24])
            src=base64.b64encode(data).decode()
            images.add(file)
            body.append(f'''<figure class="overview"><div><button type="button" style="--w:{w}px" aria-expanded="false" onclick="this.setAttribute('aria-expanded',this.getAttribute('aria-expanded')==='false'?'true':'false')"><img alt="{esc(alt)}" width="{w}" height="{h}" src="data:image/png;base64,{src}"></button></div><figcaption>{esc(alt)} · Select to zoom</figcaption></figure>''')
        elif block.startswith('#'):
            n=len(block)-len(block.lstrip('#'))
            label=block[n:].strip()
            if n==1:title=label
            attr=''
            if n==2:
                anchor='section-'+str(len(nav)+1)
                nav.append(f'<a href="#{anchor}">{esc(label)}</a>')
                attr=f' id="{anchor}"'
            body.append(f'<h{n}{attr}>{inline(label)}</h{n}>')
        elif block.startswith('|'):
            rows=[[c.strip() for c in l.strip('|').split('|')] for l in block.splitlines()]
            if len(rows)<2 or any(len(r)!=len(rows[0]) for r in rows):raise ValueError(block)
            body.append('<div><table>')
            for i,r in enumerate(rows):
                if i==1:continue
                tag='th' if not i else 'td'
                body.append('<tr>'+''.join(f'<{tag}>{inline(c)}</{tag}>' for c in r)+'</tr>')
            body.append('</table></div>')
        elif block.startswith('- '):
            body.append('<ul>'+''.join('<li>'+inline(l[2:])+'</li>' for l in block.splitlines())+'</ul>')
        else:
            body.append('<p>'+inline(block)+'</p>')
    if not nav or not title:raise ValueError('Need # title and ## sections')
    out.mkdir(parents=True,exist_ok=False)
    result=template.replace('@@NAV@@',''.join(nav)).replace('@@TITLE@@',esc(title)).replace('@@BODY@@',''.join(body))
    (out/'ECS-capacity.html').write_text(result)
    (out/'ECS-capacity.md').write_text('\n\n'.join(md)+'\n')
    for f in sorted(images|{p.name for p in root.glob('*.csv')}):
        if (root/f).is_symlink():raise ValueError(f)
        shutil.copyfile(root/f,out/f)
    files=list(out.iterdir())
    archive=out/'ECS-capacity-handoff.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for f in files:z.write(f,f.name)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() or any(z.read(f.name)!=f.read_bytes() for f in files):
            raise ValueError('Archive verification failed')
    print(archive, len(files), 'files verified')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--step',type=int,default=15)
    args=parser.parse_args()
    fallback=args.step
    build(args.stage,args.out)
