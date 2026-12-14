import json,re,webbrowser,time,subprocess
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import quote
from urllib.request import Request,urlopen
from pathlib import Path
from bs4 import BeautifulSoup
roles=['TOP','JUNGLE','MID','ADCARRY','SUPPORT']
def season(html):
    t=' '.join(BeautifulSoup(html,'html.parser').stripped_strings).replace(',','')
    s,n,w=re.search(r'(S\d+) 플레이 스타일 전체 랭크 기준 · (\d+)게임 게임 \d+ (\d+)승',t).groups()
    counts=list(map(int,re.findall(r'(\d+)게임',t.split('포지션 비중 ')[1].split('선호 역할군')[0])))
    assert len(counts)==5 and sum(counts)>0
    i=counts.index(max(counts))
    k,d,a,b,c,e=map(float,re.search(r'킬 관여율 ([\d.]+)% 팀 피해 비중 ([\d.]+)% DPM ([\d.]+) CSM ([\d.]+) GPM ([\d.]+) VSPM ([\d.]+)',t).groups())
    return dict(counts=dict(zip(roles,counts)),note=f'{s} 전체 랭크 {n}경기 · {w}승 · 주 포지션 {counts[i]}경기 · 지표는 모든 포지션 합산',role=roles[i],v=[c,e,b,a,k,d])
def recent(name,tag,key):
    def get(path,server='asia'):
        req=Request('https://'+server+'.api.riotgames.com/'+path,headers={'X-Riot-Token':key})
        with urlopen(req,timeout=12) as res:return json.load(res)
    uid=get('riot/account/v1/accounts/by-riot-id/'+name+'/'+tag)['puuid']
    base='lol/match/v5/matches/'
    ids=get(base+'by-puuid/'+uid+'/ids?queue=420&count=10')
    games=[]
    def metrics(p):
        team=[x for x in players if x['teamId']==p['teamId']]
        return [p['goldEarned']/m,p['visionScore']/m,(p['totalMinionsKilled']+p['neutralMinionsKilled'])/m,p['totalDamageDealtToChampions']/m,100*(p['kills']+p['assists'])/max(1,sum(x['kills'] for x in team)),100*p['totalDamageDealtToChampions']/max(1,sum(x['totalDamageDealtToChampions'] for x in team))]
    for mid in ids:
        info=get(base+mid)['info']
        m=info['gameDuration']/60
        players=info['participants']
        p=next(x for x in players if x['puuid']==uid)
        r=p['teamPosition']
        if m<5 or not r or p.get('gameEndedInEarlySurrender'):continue
        o=next((x for x in players if x['teamId']!=p['teamId'] and x['teamPosition']==r),None)
        games.append((dict(MIDDLE='MID',BOTTOM='ADCARRY',UTILITY='SUPPORT').get(r,r),metrics(p),p['win'],(o['puuid'],metrics(o)) if o else None))
    if not games:raise ValueError()
    role=max(dict.fromkeys(g[0] for g in games),key=lambda r:sum(g[0]==r for g in games))
    sub=[g for g in games if g[0]==role]
    out=dict(counts={r:sum(g[0]==r for g in games) for r in roles},role=role,note=f'최근 솔로랭크 {len(ids)}경기 중 유효 {len(games)}경기 · 주 포지션 {len(sub)}경기만 분석 · {sum(g[2] for g in sub)}승',v=[sum(col)/len(sub) for col in zip(*(g[1] for g in sub))])
    def tier(u):
        return next((x['tier'] for x in get('lol/league/v4/entries/by-puuid/'+u,'kr') if x['queueType']=='RANKED_SOLO_5x5'),None)
    try:
        t=tier(uid)
        peers=[]
        if t:
            for *_,o in sub:
                if o:
                    time.sleep(.25)
                    if tier(o[0])==t:peers.append(o[1])
            out.update(tier=t,peers=peers)
    except Exception:pass
    return out
class Handler(BaseHTTPRequestHandler):
    def send(self,body,mime,status=200):
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        self.send(Path(__file__).with_name('index.html').read_bytes(),'text/html')
    def do_POST(self):
        if self.headers.get('Origin')!='http://127.0.0.1:8766' or self.headers.get('Content-Type')!='application/json':return self.send_error(403)
        try:
            j=json.loads(self.rfile.read(min(int(self.headers['Content-Length']),1024)))
            name,tag=[quote(x.strip(),safe='') for x in j['id'].split('#')]
            if j['live']:
                data=recent(name,tag,j['key'])
            else:
                url='https://op.gg/ko/lol/summoners/kr/'+name+'-'+tag.upper()+'/style'
                data=season(subprocess.check_output(['curl.exe','-fsSL','--max-time','20',url]).decode())
            self.send(json.dumps(data).encode(),'application/json')
        except Exception as e:
            self.send(str(getattr(e,'code','')).encode(),'text/plain',400)
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8766),Handler)
    webbrowser.open('http://127.0.0.1:8766')
    server.serve_forever()

