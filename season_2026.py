"""Build aggregate-only 2026 views. Run with a local Oracle's Elixir CSV and Data Dragon 16.20.1 champion.json."""
from collections import Counter,defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import quantiles
import csv,sys,json,re
from update_season import build
root=Path(__file__).parent
roles=dict(top='TOP',jng='JUNGLE',mid='MID',bot='ADCARRY',sup='SUPPORT')
groups=defaultdict(list)
with open(sys.argv[1],encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        day=r['date'][:10]
        if r['position'] not in roles:continue
        if r['league']=='LCK' and r['split']=='Rounds 3-4':
            if '2026-07-29'<=day<='2026-08-23' and r['playoffs']=='0':stage='R'
            elif '2026-08-29'<=day<='2026-09-13' and r['playoffs']=='1':stage='P'
            else:continue
        elif r['league']=='WLDs' and '2026-10-15'<=day<='2026-11-14':
            stage='I' if day<'2026-10-22' else 'W'
        else:continue
        assert r['datacompleteness']=='complete'
        groups[stage,r['gameid']].append(r)
counts=Counter(x[0] for x in groups)
print(counts)
assert counts['R'] in (98,99) and counts['P']==41 and counts['W']==76 and counts['I']==22
for rows in groups.values():
    assert len(rows)==10 and len({r['champion'] for r in rows})==10
    assert len({r['teamname'] for r in rows})==2
    assert len({(r['teamname'],r['position']) for r in rows})==10
    for t in {r['teamname'] for r in rows}:
        team=[r for r in rows if r['teamname']==t]
        assert abs(sum(float(r['damageshare']) for r in team)-1)<.001
        assert sum(int(r['kills']) for r in team)==int(team[0]['teamkills'])
views=[('2026 통합','RPW'),('2026 LCK 정규 3~4R','R'),('2026 LCK 플레이오프','P'),('2026 월즈 본선','W')]
out={}
with TemporaryDirectory(dir=root) as tmp:
    path=Path(tmp)/'stats.csv'
    for label,stages in views:
        with path.open('w',encoding='utf8',newline='') as f:
            writer=csv.writer(f)
            writer.writerow('ID,Player,Team,Role,Champion,GPM,VSPM,CSM,DPM,KP%,DMG%'.split(','))
            for (stage,gid),rows in groups.items():
                if stage not in stages:continue
                for r in rows:
                    if stage=='W' and r['teamname'] not in {'Gen.G','Dplus Kia','T1','Hanwha Life Esports'}:continue
                    minutes=int(r['gamelength'])/60
                    kp=(int(r['kills'])+int(r['assists']))/max(1,int(r['teamkills']))
                    writer.writerow([gid,r['playername'],r['teamname'],roles[r['position']],r['champion'],int(r['totalgold'])/minutes,int(r['visionscore'])/minutes,r['cspm'],r['dpm'],kp,r['damageshare']])
        minimum=7 if stages=='W' else 10
        obj=build(path,'16.20.1',sys.argv[2],minimum)
        obj['min']=minimum
        obj['games']=sum(1 for (st,_),rs in groups.items() if st in stages and (st!='W' or any(r['teamname'] in {'Gen.G','Dplus Kia','T1','Hanwha Life Esports'} for r in rs)))
        obj['records']=len(obj['db']['TOP'][0][0])
        for cols,players in obj['db'].values():
            for i,col in enumerate(cols):
                cols[i]=[round(x,2) for x in quantiles(col,n=100,method='inclusive')]
        obj['summary']=' · '.join(k+' '+str(obj['games']-sum(counts[x] for x in stages if x!='W') if i=='W' else counts[i])+'세트' for i,k in [('R','LCK 정규 3~4R'),('P','LCK 플레이오프'),('I','월즈 플레이인'),('W','월즈 본선')] if i in stages)
        if 'W' in stages:obj['summary']+=' · 월즈는 GEN, T1, HLE, DK 선수 기록만 반영'
        if 'R' in stages and counts['R']==98:obj['summary']+=' · 정규 99세트 중 8월 1일 GEN–DK 1세트 기록 누락'
        out[label]=obj
        print(label,obj['games'],[len(v[1]) for v in obj['db'].values()])
page=root/'index.html'
html=page.read_text(encoding='utf8')
a=html.index('const seasons=')+len('const seasons=')
b=html.index('\n',a)
old=json.loads(html[a:b])
page.write_text(html[:a]+json.dumps({**out,**{k:v for k,v in old.items() if k not in out}},separators=(',',':'))+html[b:],encoding='utf8')
