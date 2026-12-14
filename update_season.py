"""Build a season snapshot from a complete, validated LCK match CSV."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from urllib.request import urlopen
import csv, json, math, re, sys

def build(filename, patch, catalog=None, minimum=10):
    if not re.fullmatch(r'\d+\.\d+\.\d+', patch):
        raise ValueError("Expected Data Dragon patch x.y.z")
    url = f'https://ddragon.leagueoflegends.com/cdn/{patch}/data/ko_KR/champion.json'
    with open(catalog,'rb') if catalog else urlopen(url,timeout=20) as f:
        data=json.load(f)
    if data['version'] != patch:
        raise ValueError('Patch mismatch')
    normalize=lambda x: re.sub('[^a-z0-9]', '', x.lower())
    ids={normalize(x):x for x in data['data']}
    ids.update(wukong='MonkeyKing',renataglasc='Renata')
    db, profiles, labels = {}, {}, {}
    with open(filename,encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    if not rows or len(rows)%10 or len({tuple(r.values()) for r in rows})!=len(rows):
        raise ValueError('Empty, incomplete or duplicate records')
    for role in ['TOP','JUNGLE','MID','ADCARRY','SUPPORT']:
        by=defaultdict(list)
        teams=defaultdict(Counter)
        picks=defaultdict(Counter)
        for r in rows:
            if r['Role']!=role:continue
            name=r['Player']
            if not re.fullmatch(r'[\w .-]+',name):raise ValueError(name)
            values=[round(float(r[k])*(100 if '%' in k else 1),3) for k in ['GPM','VSPM','CSM','DPM','KP%','DMG%']]
            if not all(math.isfinite(x) and x>=0 for x in values) or max(values[-2:])>100:raise ValueError(name)
            by[name].append(values)
            teams[name][r['Team']]+=1
            key=ids[normalize(r['Champion'])]
            labels[key]=data['data'][key]['name']
            picks[name][key]+=1
        players=[[n,[round(mean(c),3) for c in zip(*v)],len(v)] for n,v in by.items() if len(v)>=minimum]
        if sum(map(len,by.values()))*5!=len(rows) or len(players)<3:raise ValueError(role)
        db[role]=[list(zip(*sum(by.values(),[]))),players]
        profiles[role]={n:[' / '.join(teams[n]),dict(picks[n].most_common())] for n,_,_ in players}
    return dict(db=db,profiles=profiles,labels=labels,patch=patch,games=len(rows)//10)

if __name__=='__main__':
    path=Path(__file__).with_name('index.html')
    html=path.read_text(encoding='utf8')
    label=sys.argv[2]
    if not re.fullmatch(r'[0-9]{4} LCK [가-힣A-Za-z0-9 .-]+',label):raise ValueError('Season label')
    start=html.index('const seasons=')+len('const seasons=')
    end=html.index('\n',start)
    seasons=json.loads(html[start:end])
    seasons[label]=build(sys.argv[1],sys.argv[3],*sys.argv[4:])
    path.write_text(html[:start]+json.dumps(seasons,separators=(',',':'))+html[end:],encoding='utf8')
    print(label,seasons[label]['games'],'games')
