import json
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import quote
from urllib.request import Request, urlopen
from server import season


def lookup(riot_id):
    name, tag = (s.strip() for s in riot_id.split('#'))
    if not re.fullmatch(r'[\w ]{1,32}', name) or not re.fullmatch(r'[\w]{1,8}', tag):
        raise ValueError()
    slug = quote(name, safe='') + '-' + quote(tag.upper(), safe='')
    url = 'https://op.gg/ko/lol/summoners/kr/' + slug + '/style'
    with urlopen(Request(url, headers={'Accept-Language': 'ko-KR'}), timeout=8) as r:
        return season(r.read(5000000).decode('utf-8'))


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 256 or self.headers.get_content_type() != 'application/json':
                raise ValueError()
            data = lookup(json.loads(self.rfile.read(length))['id'])
            status = 200
        except Exception:
            data, status = {'error': 'Profile unavailable'}, 422
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
