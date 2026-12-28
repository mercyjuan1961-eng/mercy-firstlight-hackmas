"""MERCY FIRSTLIGHT — private prototype, built during Hack-mas.
No external writes. Github mode requires a real Fly Sprite gateway.
"""
from __future__ import annotations
import json, os, re, subprocess, urllib.parse, urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE=Path(__file__).resolve().parent
FIXTURE=[
 {"number":101,"title":"Keyboard navigation cannot reach Save button","labels":["accessibility","priority:high","estimate:5"],"body":"Keyboard-only users cannot save settings. Reproduce using Tab.","updated_at":"2026-12-27T15:40:00Z"},
 {"number":102,"title":"Save button unreachable with keyboard navigation","labels":["accessibility","estimate:5"],"body":"Focus order skips Save. Similar to #101.","updated_at":"2026-12-28T07:20:00Z"},
 {"number":103,"title":"Document setup instructions on Windows","labels":["documentation","estimate:10","good first issue"],"body":"Add setup steps for the current release.","updated_at":"2026-12-26T14:00:00Z"},
 {"number":104,"title":"Export crashes on empty records","labels":["bug","blocker","estimate:10"],"body":"Export of an empty list raises an error. Reproduce with no records.","updated_at":"2026-12-28T08:30:00Z"},
 {"number":105,"title":"Add optional dark theme","labels":["enhancement","estimate:30"],"body":"Consider adding a new appearance option.","updated_at":"2026-12-23T09:10:00Z"},
 {"number":106,"title":"Unexpected rendering in Safari","labels":["bug","needs info"],"body":"Browser version and reproduction steps missing.","updated_at":"2026-12-25T13:40:00Z"},
 {"number":107,"title":"Translate onboarding screen into Spanish","labels":["documentation","estimate:15"],"body":"Review the English source and draft translation.","updated_at":"2026-12-26T11:10:00Z"},
]
PUBLIC_REPO='github/docs'
CONNECTOR_NAME='github-public-firstlight'
STOP={'with','the','is','a','an','on','in','to','of','for','when','can','cannot'}

def clean_text(value,limit):
 return ' '.join(str(value or '').split())[:limit]

def normalize(item,repo=None):
 if not isinstance(item,dict) or 'pull_request' in item: return None
 n=item.get('number'); title=clean_text(item.get('title'),180)
 if type(n) is not int or n<1 or not title: return None
 labels=item.get('labels',[]); labels=labels if isinstance(labels,list) else []
 ls=[]
 for l in labels[:40]:
  val=clean_text(l.get('name') if isinstance(l,dict) else l,60).lower()
  if val: ls.append(val)
 return dict(number=n,title=title,labels=ls,body=clean_text(item.get('body'),700),updated_at=clean_text(item.get('updated_at'),40),url=f'https://github.com/{repo}/issues/{n}' if repo else None)

def tokens(s):
 return set(re.findall('[a-z0-9]+',s.lower()))-STOP

def similarity(a,b):
 x,y=tokens(a),tokens(b);return len(x&y)/len(x|y) if x|y else 0

def estimate(labels):
 for l in labels:
  m=re.fullmatch(r'estimate[: -](5|10|15|20|25|30|45|60)',l)
  if m:return int(m.group(1)), 'explicit estimate label'
 return None,'No verified estimate; needs triage'

def score_issue(item,priority):
 ls=set(item['labels']); score=0; reasons=[]
 for tags,points,label in [({'blocker','critical','priority:critical'},100,'Documented blocker'),({'priority:high','high priority','p1'},45,'Explicit high priority'),({'accessibility','a11y'},30,'Accessibility'),({'bug','regression'},22,'Bug'),({'documentation','docs'},10,'Documentation'),({'good first issue'},8,'Good first issue')]:
  if ls&tags: score+=points;reasons.append(label)
 if priority=='accessibility' and ls&{'accessibility','a11y'}:score+=35;reasons.append('Your accessibility focus')
 if priority=='documentation' and ls&{'documentation','docs'}:score+=35;reasons.append('Your documentation focus')
 if ls&{'needs info','needs-information','needs info.'}:score-=12;reasons.append('Missing information')
 if not reasons: reasons=['No explicit priority labels']
 return score,reasons

def build_plan(items,budget,priority,completed=None,repo=None):
 if type(budget) is not int or budget not in (15,30,60): raise ValueError('Choose a 15, 30 or 60 minute budget.')
 if priority not in ('balanced','accessibility','documentation'):raise ValueError('Unknown priority.')
 completed={n for n in (completed or []) if type(n) is int}
 rows=[r for i in items if (r:=normalize(i,repo)) is not None]
 unique={r['number']:r for r in rows};rows=list(unique.values()); ranked=[]
 for r in rows:
  r=dict(r); rank,reasons=score_issue(r,priority); mins, basis=estimate(r['labels']);r.update(score=rank,reasons=reasons,minutes=mins,estimate_basis=basis,duplicate_of=None)
  ranked.append(r)
 ranked.sort(key=lambda i:(-i['score'],i['number']))
 anchor=[];dupes=[]
 for row in ranked:
  match=next((x for x in anchor if similarity(x['title'],row['title'])>=0.60 and len(tokens(row['title']))>=3),None)
  if match:
   row['duplicate_of']=match['number'];row['reasons'].append('Possible duplicate, verify before action');dupes.append(row)
  else: anchor.append(row)
 left=budget;selected=[];deferred=[];done=[]
 for row in anchor+dupes:
  if row['number'] in completed:done.append(row);continue
  if row['duplicate_of'] is not None:
   row['status']='verify_duplicate';deferred.append(row);continue
  if row['minutes'] is None:
   row['status']='needs_estimate';deferred.append(row);continue
  if row['minutes']>left:
   row['status']='over_budget';deferred.append(row);continue
  row['status']='planned';selected.append(row);left-=row['minutes']
 return dict(selected=selected,deferred=deferred,completed=done,issues=len(rows),used=budget-left,budget=budget,remaining=left,duplicates=len(dupes),repo=repo,updated_at=datetime.now(timezone.utc).isoformat())

def find_gateway():
 # Real Sprites connector only, no API key in application.
 result=subprocess.run(['sprite-env','connectors','find',CONNECTOR_NAME],capture_output=True,text=True,timeout=10,check=True)
 x=json.loads(result.stdout)
 if x.get('match')!='connected':raise RuntimeError('GitHub connector not connected or access restricted.')
 base=x.get('connector',{}).get('gateway_base_url','');u=urllib.parse.urlparse(base)
 if u.scheme!='http' or u.netloc!='sprite.internal' or not u.path.startswith('/v1/gateway/custom_api/') or u.query or u.fragment:raise RuntimeError('Unexpected Sprite connector gateway.')
 return base.rstrip('/')

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def fetch_issues(repo):
 if repo!=PUBLIC_REPO: raise ValueError('Only the explicitly selected public issue repository is allowed.')
 base=find_gateway();url=base+'/repos/'+repo+'/issues?state=open&per_page=50'
 req=urllib.request.Request(url,method='GET',headers={'Accept':'application/vnd.github+json','User-Agent':'Mercy-FIRSTLIGHT'})
 with urllib.request.build_opener(NoRedirect).open(req,timeout=12) as res:
  raw=res.read(2_000_001)
 if len(raw)>2_000_000:raise RuntimeError('Connector response too large.')
 data=json.loads(raw)
 if not isinstance(data,list):raise RuntimeError('Unexpected connector response.')
 # Keep only necessary public issue metadata; no user IDs, comments, or raw issue bodies.
 return [{k:x[k] for k in ('number','title','labels','updated_at','pull_request') if k in x} for x in data[:50] if isinstance(x,dict)]

class Handler(BaseHTTPRequestHandler):
 server_version='FIRSTLIGHT/0.1'
 def log_message(self,fmt,*args):pass
 def respond(self,status,payload,content_type='application/json; charset=utf-8'):
  self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'");self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)
 def js(self,status,data):self.respond(status,json.dumps(data,ensure_ascii=False).encode())
 def do_GET(self):
  if self.path=='/':self.respond(200,(HERE/'index.html').read_bytes(),'text/html; charset=utf-8')
  elif self.path=='/api/health':self.js(200,{'status':'ok','configured_repo':True})
  else:self.js(404,{'error':'Not found'})
 def do_POST(self):
  if self.path!='/api/plan':self.js(404,{'error':'Not found'});return
  try:
   size=int(self.headers.get('Content-Length','0'))
   if size<1 or size>10000:raise ValueError('Invalid data size.')
   p=json.loads(self.rfile.read(size));mode=p.get('mode');done=p.get('completed',[])
   if not isinstance(done,list) or len(done)>100:raise ValueError('Invalid selection.')
   if mode=='fixture':data=FIXTURE;repo=None;source='Simulated demonstration dataset';verified=False
   elif mode=='github':
    repo=PUBLIC_REPO;data=fetch_issues(repo);source='Public GitHub issue metadata via real Fly Sprite custom API connector (no account credential)';verified=True
   else:raise ValueError('Choose a data source.')
   result=build_plan(data,p.get('budget'),p.get('priority'),done,repo);result.update(source=source,connector_verified=verified,mode=mode,data_limit=50 if verified else len(data));self.js(200,result)
  except (ValueError,TypeError,AttributeError,json.JSONDecodeError) as e:self.js(400,{'error':'Invalid request or repository not configured.'})
  except (RuntimeError,FileNotFoundError,subprocess.SubprocessError,urllib.error.URLError,OSError):self.js(503,{'error':'Live connector unavailable. Select demo mode to use clearly simulated records. No live result was produced.'})

def run():ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Handler).serve_forever()
if __name__=='__main__':run()
