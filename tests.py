"""Exercise the live browser entrypoint with intercepted OAuth/provider calls."""
import os,json,threading,functools,base64,hashlib,tempfile
from pathlib import Path
from urllib.parse import urlsplit,parse_qs,urlencode
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parent
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
model='openai/gpt-5.4-nano'; test_key='sk_mock_no_actual_access'; calls=[]; auth={}; errors=[]; bad=[]; checks=0
policy={'paid':False,'bad':False,'error':None,'slow':False}; held=[]
art={'title':'Test composition','background':'#f4f0e0','strokes':[{'color':'#335b4d','points':[[10,10],[990,10],[990,615],[10,615]],'fill':True,'width':2},{'color':'#e2bb72','points':[[20,520],[500,120],[980,520]],'fill':True,'width':2},{'color':'#ffffff','points':[[100,300],[900,400]],'fill':False,'width':5}]}
def check(value,name):
 global checks
 assert value,name
 checks+=1;print('PASS',name,flush=True)
def mock(route):
 req=route.request; u=urlsplit(req.url)
 headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Authorization,Content-Type','Access-Control-Allow-Methods':'GET,POST,OPTIONS'}
 if u.hostname=='127.0.0.1':route.continue_();return
 if req.method=='OPTIONS':route.fulfill(status=204,headers=headers);return
 if u.hostname=='enter.pollinations.ai' and u.path=='/authorize':
  auth.update({k:v[0] for k,v in parse_qs(u.query).items()});route.fulfill(status=200,content_type='text/html',body='<h1>Mock consent</h1>');return
 if u.hostname=='enter.pollinations.ai' and u.path=='/api/oauth/token':
  pars={k:v[0] for k,v in parse_qs(req.post_data).items()};auth['token_request']=pars
  pkce=base64.urlsafe_b64encode(hashlib.sha256(pars['code_verifier'].encode()).digest()).decode().rstrip('=')
  assert pkce==auth['code_challenge'] and pars['redirect_uri']==url and pars['grant_type']=='authorization_code'
  route.fulfill(status=200,json={'access_token':test_key,'expires_in':604800},headers=headers);return
 if u.hostname=='gen.pollinations.ai' and u.path=='/v1/models':
  calls.append(('catalog',None));route.fulfill(status=200,json={'data':[{'id':model,'paid_only':policy['paid'],'supported_endpoints':['/v1/chat/completions']}]},headers=headers);return
 if u.hostname=='gen.pollinations.ai' and u.path=='/v1/chat/completions':
  assert req.headers['authorization']=='Bearer '+test_key
  data=req.post_data_json;assert data['model']==model and data['response_format']=={'type':'json_object'} and data['stream'] is False
  calls.append(('gen',data))
  if policy['slow']:held.append(route);return
  if policy['error']:route.fulfill(status=policy['error'],json={'error':'mock'},headers=headers);return
  payload=json.loads(json.dumps(art))
  if policy['bad']:payload['strokes'][0]['points'][0][0]=1001
  route.fulfill(status=200,json={'choices':[{'message':{'content':json.dumps(payload)}}]},headers=headers);return
 bad.append(u.hostname+u.path);route.abort()
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
 context=browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1,accept_downloads=True)
 context.route('**/*',mock);page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url)
 expect(page.locator('#state')).to_have_text('Sample · complete');check(not calls,'first paint sample has zero API calls')
 check(page.evaluate('document.documentElement.scrollWidth===innerWidth'),'no desktop horizontal overflow')
 check(page.locator('#cancel').is_hidden(),'cancel hidden when idle')
 page.screenshot(path=str(root/'strokelab-desktop.png'),full_page=True)
 before=page.locator('#canvas').evaluate('c=>c.toDataURL()'); page.locator('#play').click();expect(page.locator('#state')).to_have_text('Sample · painting');page.wait_for_timeout(500);page.locator('#play').click();expect(page.locator('#state')).to_have_text('Sample · paused');pause_value=page.locator('#scrubber').input_value();page.wait_for_timeout(180)
 check(page.locator('#scrubber').input_value()==pause_value,'pause freezes progress')
 check(page.locator('#canvas').evaluate('c=>c.toDataURL()')!=before,'replay changes actual rendered pixels')
 page.locator('#scrubber').evaluate("e=>{e.value='600';e.dispatchEvent(new Event('input',{bubbles:true}))}")
 check(page.locator('#scrubber').input_value()=='600','timeline scrubs to requested progress')
 page.locator('#speed').select_option('4');page.locator('#restart').click();expect(page.locator('#scrubber')).to_have_value('0');check(True,'restart resets playback')
 with page.expect_download() as dl:page.locator('#export').click()
 f=Path(dl.value.path()); check(f.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'),'PNG download is valid image')
 page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('Connect Pollinations');check(not calls,'signed-out generation blocked before requests')
 page.locator('#prompt').fill('A fox in ink');page.locator('[data-style="Ink"]').click();page.locator('#connect').click();page.wait_for_url('https://enter.pollinations.ai/authorize?**')
 check(auth['models']==model and auth['budget']=='1' and auth['expiry']=='7' and auth['code_challenge_method']=='S256','Pay restricts model, budget and expiry with PKCE')
 page.goto(url+'?'+urlencode({'code':'mockcode','state':auth['state']}));expect(page.locator('#connection')).to_have_text('Connected');check(page.url==url and 'token_request' in auth,'callback validates state, exchanges and removes URL code')
 check(page.locator('#prompt').input_value()=='A fox in ink' and page.locator('[data-style="Ink"]').get_attribute('aria-pressed')=='true','prompt and style restored after callback')
 page.locator('#generate').click();expect(page.locator('#art-title')).to_have_text('Test composition');expect(page.locator('#state')).to_have_text('AI · painting');check([x[0] for x in calls]==['catalog','gen'],'eligible one-request generation path')
 check(json.loads(calls[-1][1]['messages'][1]['content'])=={'scene':'A fox in ink','style':'Ink'},'selected prompt and style included')
 page.locator('#play').click();page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}");expect(page.locator('#state')).to_have_text('AI · complete');check(page.locator('#canvas').evaluate("c=>Array.from(c.getContext('2d').getImageData(500,500,1,1).data).slice(0,3)")==[226,187,114],'model-supplied geometry rendered to canvas')
 last=page.locator('#canvas').evaluate('c=>c.toDataURL()');policy['paid']=True;calls.clear();page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('No generation was sent');check([x[0] for x in calls]==['catalog'],'paid-only catalog fails closed')
 policy['paid']=False;policy['bad']=True;page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('outside the canvas');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==last,'malformed geometry preserves previous drawing')
 policy['bad']=False;policy['error']=429;page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('busy');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==last,'rate-limit failure preserves canvas');policy['error']=None
 policy['slow']=True;page.locator('#generate').click();expect(page.locator('#loading')).to_be_visible();page.locator('#cancel').click();expect(page.locator('#message')).to_contain_text('stopped');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==last,'cancel preserves existing drawing');policy['slow']=False
 for route in held:
  try:route.abort()
  except Exception:pass
 held.clear()
 page.locator('#connect').click();expect(page.locator('#connection')).to_have_text('Not connected');check(page.evaluate("sessionStorage.getItem('strokelab.v1.token')===null"),'disconnect clears key')
 mobile=context.new_page();mobile.set_viewport_size({'width':390,'height':844});mobile.goto(url);expect(mobile.locator('#state')).to_have_text('Sample · complete');check(mobile.evaluate('document.documentElement.scrollWidth===innerWidth'),'mobile no horizontal overflow');mobile.screenshot(path=str(root/'strokelab-mobile.png'),full_page=True);mobile.locator('#sample').click();mobile.wait_for_timeout(700);check(mobile.locator('#canvas').evaluate('c=>{const r=c.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}'),'mobile sample scrolls painting into view');mobile.locator('#play').click()
 mobile.locator('#connect').click();mobile.wait_for_url('https://enter.pollinations.ai/authorize?**');auth.pop('token_request',None);mobile.goto(url+'?code=mockcode&state=wrong');expect(mobile.locator('#message')).to_contain_text('could not be verified');check('token_request' not in auth,'wrong state rejected before token exchange')
 check(not errors and not bad,'no unexpected JS errors or external requests')
 context.unroute_all(behavior='ignoreErrors'); context.close();browser.close()
print(f'{checks} browser checks passed');server.shutdown()
