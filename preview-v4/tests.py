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
model='openai/gpt-5.4-mini'; nano='openai/gpt-5.4-nano'; astra='openai/gpt-6.3-astra'; test_key='sk_mock_no_actual_access'; calls=[]; auth={}; errors=[]; bad=[]; checks=0
policy={'paid':False,'bad':False,'error':None,'slow':False,'payload':None,'json':True,'image':True}; held=[]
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
  calls.append(('catalog',None));route.fulfill(status=200,json={'data':[{'id':m,'paid_only':policy['paid'],'supported_endpoints':['/v1/chat/completions'],'supported_parameters':['response_format'] if policy['json'] else [],'input_modalities':['text','image'] if policy['image'] else ['text'],'pricing':{'currency':'pollen','promptTextTokens':'0.0000005625','completionTextTokens':'0.000003375'}} for m in (model,nano,astra)]},headers=headers);return
 if u.hostname=='gen.pollinations.ai' and u.path=='/v1/chat/completions':
  assert req.headers['authorization']=='Bearer '+test_key
  data=req.post_data_json;assert data['model']==auth.get('models') and data['response_format']=={'type':'json_object'} and data['stream'] is False
  calls.append(('gen',data))
  if policy['slow']:held.append(route);return
  if policy['error']:route.fulfill(status=policy['error'],json={'error':'mock'},headers=headers);return
  payload=json.loads(json.dumps(policy['payload'] or art))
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
 check(json.loads(calls[-1][1]['messages'][1]['content'])=={'scene':'A fox in ink','style':'Ink'},'selected prompt and style included');check('anatomy and proportions' in calls[-1][1]['messages'][0]['content'] and 'compact tuples' in calls[-1][1]['messages'][0]['content'],'style guidance and curve schema included');check('current catalog' in page.locator('#price-note').inner_text(),'price updates from catalog')
 page.locator('#play').click();page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}");expect(page.locator('#state')).to_have_text('AI · complete');check(page.locator('#canvas').evaluate("c=>Array.from(c.getContext('2d').getImageData(500,500,1,1).data).slice(0,3)")==[226,187,114],'model-supplied geometry rendered to canvas')
 last=page.locator('#canvas').evaluate('c=>c.toDataURL()');policy['paid']=True;calls.clear();page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('No generation was sent');check([x[0] for x in calls]==['catalog'],'paid-only catalog fails closed')
 policy['paid']=False;policy['json']=False;calls.clear();page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('No generation was sent');check([x[0] for x in calls]==['catalog'],'missing JSON response capability blocks generation');policy['json']=True;policy['bad']=True;page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('outside the canvas');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==last,'malformed geometry preserves previous drawing')
 policy['bad']=False;policy['error']=429;page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('busy');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==last,'rate-limit failure preserves canvas');policy['error']=None
 policy['slow']=True;page.locator('#generate').click();expect(page.locator('#loading')).to_be_visible();page.locator('#cancel').click();expect(page.locator('#message')).to_contain_text('stopped');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==last,'cancel preserves existing drawing');policy['slow']=False
 for route in held:
  try:route.abort()
  except Exception:pass
 held.clear()

 # Rich model geometry: true closed Bezier, ellipse, opacity and gradient with visible color difference.
 rich={'title':'Rich composition','background':'#111111','strokes':[{'kind':'path','color':'#aaaaaa','fill':True,'width':2,'commands':[['M',100,100],['C',100,500,900,500,900,100],['Z']],'gradient':{'from':[100,100],'to':[900,100],'colors':['#ff0000','#0000ff']}},{'kind':'ellipse','color':'#ffffff','fill':True,'width':2,'center':[500,350],'radii':[60,45],'opacity':0.5},{'kind':'path','color':'#ffff00','fill':False,'width':8,'commands':[['M',50,500],['Q',500,300,950,500]]}]};policy['payload']=rich
 page.locator('#generate').click();expect(page.locator('#art-title')).to_have_text('Rich composition');page.locator('#play').click();page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}");expect(page.locator('#state')).to_have_text('AI · complete')
 pixel=lambda x,y:page.locator('#canvas').evaluate("(c,p)=>Array.from(c.getContext('2d').getImageData(p[0],p[1],1,1).data).slice(0,3)",[x,y])
 left=pixel(300,180);right=pixel(700,180);check(left[0]>left[2] and right[2]>right[0],'actual gradient changes color across curved filled shape');check(pixel(500,350)[0]>150 and pixel(500,350)[2]>150,'ellipse and opacity render over curved fill');check(pixel(500,400)[0]>180 and pixel(500,400)[1]>180,'quadratic stroke follows curved midpoint')
 finished=page.locator('#canvas').evaluate('c=>c.toDataURL()');page.locator('#scrubber').evaluate("e=>{e.value='200';e.dispatchEvent(new Event('input',{bubbles:true}))}");check(page.locator('#canvas').evaluate('c=>c.toDataURL()')!=finished,'rich painting timeline is actual progressive draw');page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}");check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==finished,'rich replay scrubbing is deterministic')
 for bad_mark,msg in [({'kind':'path','color':'#eeeeee','fill':False,'width':2,'commands':[['M',100,100],['C',100,100,1000,100,1010,500]]},'outside the canvas'),({'kind':'ellipse','color':'#aaaaaa','fill':True,'width':2,'center':[50,50],'radii':[90,20]},'outside the canvas'),({'kind':'path','color':'#aaaaaa','fill':True,'width':2,'commands':[['M',10,10],['Q',100,100,200,50]],'gradient':{'from':[5,5],'to':[5,5],'colors':['#ffffff','#000000']}},'invalid gradient'),({'kind':'path','color':'#aaaaaa','fill':False,'width':4,'commands':[['M',10,10],['X',200,300]]},'invalid stroke'),({'kind':'ellipse','color':'#dddddd','fill':True,'width':2,'opacity':2,'center':[400,300],'radii':[50,30]},'invalid stroke')]:
  policy['payload']={'title':'Bad','background':'#ffffff','strokes':[bad_mark]};page.locator('#generate').click();expect(page.locator('#message')).to_contain_text(msg);check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==finished,'malformed rich geometry blocked: '+msg)
 # Live-format recovery must not consume another request or replace a bad drawing.
 compact_good=['p','#315548',1,2,[['M',200,200],['L',400,200],['L',350,350],['Z']]]
 compact_variant=['ellipse','#e2bb72',True,2,[550,300,60,40],None,'gouache']
 policy['payload']={'title':'Recovered composition','background':'#ffffff','strokes':[compact_good]*10+[compact_variant,['p','#335b4d',1,2,[['M',40,40],['X',40,100]]]]}
 calls.clear();page.locator('#generate').click();expect(page.locator('#art-title')).to_have_text('Recovered composition');expect(page.locator('#message')).to_contain_text('1 format repairs, 1 invalid marks omitted');check([x[0] for x in calls]==['catalog','gen'],'minor format mistakes and one bad mark recover locally using a single request')
 page.locator('#play').click();page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}");expect(page.locator('#state')).to_have_text('AI · complete');check(pixel(550,300)!=[255,255,255],'recovered ellipse actually renders')
 recovered=page.locator('#canvas').evaluate('c=>c.toDataURL()')
 policy['payload']={'title':'Too much malformed','background':'#ffffff','strokes':[compact_good]*10+[['p','#111111',1,2,[['M',30,20],['X',70,70]]]]*2};calls.clear();page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('invalid stroke');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==recovered and [x[0] for x in calls]==['catalog','gen'],'excess bad marks fail closed and preserve previous art')
 policy['payload']=None
 # Painterly rendering and explicit multimodal finish pass.
 brush={'title':'Pressure study','background':'#ffffff','strokes':[{'kind':'path','color':'#132d45','fill':False,'width':40,'brush':'ink','grain':0,'pressure':[.12,1.5],'commands':[['M',100,100],['L',900,100]]},{'kind':'path','color':'#edbf78','fill':True,'width':2,'brush':'gouache','grain':1,'commands':[['M',100,200],['L',900,200],['L',900,420],['L',100,420],['Z']]},{'kind':'path','color':'#5a8f91','fill':False,'width':15,'brush':'dry','grain':1,'pressure':[.3,1.2],'commands':[['M',150,500],['Q',500,470,850,500]]}]}
 policy['payload']=brush;calls.clear();page.locator('#generate').click();expect(page.locator('#art-title')).to_have_text('Pressure study');page.locator('#play').click();page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}");expect(page.locator('#state')).to_have_text('AI · complete')
 check(pixel(150,113)==[255,255,255] and pixel(850,113)!=[255,255,255],'pressure produces a genuinely tapered painted stroke')
 check(page.locator('#canvas').evaluate("c=>{const d=c.getContext('2d').getImageData(150,230,600,150).data;return new Set(Array.from({length:d.length/4},(_,i)=>d[i*4]+','+d[i*4+1]+','+d[i*4+2])).size>3}"),'gouache pigment texture has visible color variation')
 art_before=page.locator('#canvas').evaluate('c=>c.toDataURL()');page.locator('#scrubber').evaluate("e=>{e.value='200';e.dispatchEvent(new Event('input',{bubbles:true}))}");page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}");check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==art_before,'texture and pressure replay deterministically')
 expect(page.locator('#refine')).to_be_enabled();check([x[0] for x in calls]==['catalog','gen'],'finish pass is never automatic')
 policy['image']=False;calls.clear();page.locator('#refine').click();expect(page.locator('#message')).to_contain_text('No refinement was sent');check([x[0] for x in calls]==['catalog'] and page.locator('#canvas').evaluate('c=>c.toDataURL()')==art_before,'missing vision capability blocks refinement')
 policy['image']=True;policy['payload']={'title':'Bad','background':'#222222','strokes':[{'kind':'path','color':'#222222','fill':True,'width':2,'commands':[['M',1,1],['L',999,1],['L',999,624],['L',1,624],['Z']]}]};page.locator('#refine').click();expect(page.locator('#message')).to_contain_text('cover too much');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==art_before,'large replacement refinement rejected without replacing original')
 policy['payload']={'title':'replacement title','background':'#112233','strokes':[{'kind':'path','color':'#c04020','fill':False,'width':5,'brush':'ink','grain':.2,'pressure':[.5,1],'commands':[['M',200,560],['L',240,560]]}]}
 old_pixel=pixel(850,113);calls.clear();page.locator('#refine').click();expect(page.locator('#art-description')).to_contain_text('refined with 1 extra marks');expect(page.locator('#art-title')).to_have_text('Pressure study')
 check([x[0] for x in calls]==['catalog','gen'] and calls[-1][1]['messages'][1]['content'][1]['image_url']['url'].startswith('data:image/jpeg;base64,'),'explicit refinement sends only one authorized vision request')
 page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}");check(pixel(5,5)==[255,255,255] and pixel(850,113)==old_pixel and pixel(220,560)!=[255,255,255],'refinement appends detailed marks while preserving original pixels and background')
 check(page.locator('#refine-box').is_hidden(),'a successful refinement cannot repeat silently')
 policy['payload']=None
 # Exact reported failed subject, synthetic layout failure and bounded full revision.
 page.locator('#prompt').fill('Hummingbird at tree branch .');page.locator('[data-style="Gouache"]').click()
 failed={'title':'Small subject','background':'#ffffff','composition':{'subject':'Small bird','focus':[48,36,15,15],'layout':'Large foreground'},'strokes':[['p','#73502c',1,2,[['M',5,310],['L',995,310],['L',995,620],['L',5,620],['Z']]],['e','#1c3540',1,2,[515,270,35,40,0]],['e','#bb8241',1,2,[590,270,15,20,0]]]}
 policy['payload']=failed;calls.clear();page.locator('#generate').click();expect(page.locator('#art-title')).to_have_text('Small subject');expect(page.locator('#message')).to_contain_text('unusually small');page.locator('#play').click();page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}")
 check(json.loads(calls[-1][1]['messages'][1]['content'])=={'scene':'Hummingbird at tree branch .','style':'Gouache'},'exact reported subject and style reach provider')
 check('contact points' in calls[-1][1]['messages'][0]['content'] and 'foreground a huge blank slab' in calls[-1][1]['messages'][0]['content'],'composition and anatomy repair instructions present for any subject')
 check(pixel(500,500)==[115,80,44],'compact tuples faithfully render the synthetic poor draft')
 poor=page.locator('#canvas').evaluate('c=>c.toDataURL()');expect(page.locator('#revise')).to_be_enabled();check([x[0] for x in calls]==['catalog','gen'],'no automatic second request')
 policy['image']=False;calls.clear();page.locator('#revise').click();expect(page.locator('#message')).to_contain_text('No redraw was sent');check([x[0] for x in calls]==['catalog'],'redraw fails closed without vision')
 policy['image']=True;policy['paid']=True;calls.clear();page.locator('#revise').click();expect(page.locator('#message')).to_contain_text('No redraw was sent');check([x[0] for x in calls]==['catalog'],'redraw fails closed on paid-only model')
 policy['paid']=False;policy['payload']={'title':'Recomposed','background':'#d3e6cc','composition':{'subject':'Connected silhouette','focus':[24,18,52,60],'layout':'branch as diagonal, behind the bird'},'strokes':[['p','#704b30',0,18,[['M',70,490],['Q',500,440,900,560]]],['p','#436f57',1,2,[['M',300,280],['C',400,145,610,170,660,300],['Q',500,420,300,280],['Z']]],['e','#315548',1,2,[610,250,50,45,0]],['p','#111111',0,4,[['M',655,248],['L',800,220]]],['p','#905638',0,4,[['M',480,350],['L',500,450]]]]}
 calls.clear();page.locator('#revise').click();expect(page.locator('#art-title')).to_have_text('Recomposed');expect(page.locator('#revision-review')).to_be_visible();check([x[0] for x in calls]==['catalog','gen'] and calls[-1][1]['messages'][1]['content'][1]['image_url']['url'].startswith('data:image/jpeg;base64,'),'explicit redraw is one authorized vision request')
 check('Hummingbird at tree branch .' in calls[-1][1]['messages'][1]['content'][0]['text'] and 'complete new background' in calls[-1][1]['messages'][0]['content'],'redraw uses original brief and full composition instruction')
 new=page.locator('#canvas').evaluate('c=>c.toDataURL()');check(new!=poor,'candidate provides a complete alternative painting')
 page.locator('#compare').click();check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==poor,'comparison restores exact original without requests');page.locator('#compare').click();check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==new,'comparison restores exact alternative without requests')
 page.locator('#discard-revision').click();expect(page.locator('#art-title')).to_have_text('Small subject');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==poor and page.locator('#revision-box').is_hidden(),'rejecting candidate keeps original and prevents repeated redraw')
 # Invalid complete alternative: preserve the existing actual canvas.
 policy['payload']=failed;page.locator('#generate').click();expect(page.locator('#art-title')).to_have_text('Small subject');page.locator('#play').click();page.locator('#scrubber').evaluate("e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}))}")
 policy['payload']={'title':'Invalid','background':'#ffffff','strokes':[['p','#123456',1,2,[['M',1,1],['L',2000,300]]]]};calls.clear();page.locator('#revise').click();expect(page.locator('#message')).to_contain_text('Original painting kept');check(page.locator('#canvas').evaluate('c=>c.toDataURL()')==poor and len([x for x in calls if x[0]=='gen'])==1,'invalid redraw preserves original and never retries')
 policy['payload']=None
 # Studio is explicit, model-specific and capped for an affordable one-request quality test.
 calls.clear();page.locator('#quality').select_option('studio');expect(page.locator('#price-note')).to_contain_text('0.168');page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('Reconnect Pollinations');check(not calls,'Astra cannot use old Mini grant')
 page.locator('#connect').click();page.wait_for_url('https://enter.pollinations.ai/authorize?**');check(auth['models']==astra and auth['budget']=='0.25','Astra scope and conservative prefilled budget')
 page.goto(url+'?'+urlencode({'code':'mockastra','state':auth['state']}));expect(page.locator('#connection')).to_have_text('Connected');calls.clear();page.locator('#generate').click();expect(page.locator('#art-title')).to_have_text('Test composition');check([x[0] for x in calls]==['catalog','gen'] and calls[-1][1]['max_tokens']==5000 and calls[-1][1]['model']==astra,'Astra sends exactly one bounded generation request')
 # Prior authorization is model-specific: changing model must reconnect and cannot generate under old grant.
 calls.clear();page.locator('#quality').select_option('sketch');expect(page.locator('#connect')).to_have_text('Reconnect Pollinations');page.locator('#generate').click();expect(page.locator('#message')).to_contain_text('Reconnect Pollinations');check(not calls,'model change blocks all old-grant requests')
 page.locator('#connect').click();page.wait_for_url('https://enter.pollinations.ai/authorize?**');check(auth['models']==nano,'reconnect asks only selected new model');page.goto(url+'?'+urlencode({'code':'mocknano','state':auth['state']}));expect(page.locator('#connection')).to_have_text('Connected');check(page.locator('#quality').input_value()=='sketch','selected model restored after OAuth')
 page.reload();expect(page.locator('#connection')).to_have_text('Connected');check(page.locator('#quality').input_value()=='sketch','stored model grant restored on reload')
 page.evaluate("sessionStorage.setItem('strokelab.v1.token',JSON.stringify({key:'sk_mock_no_actual_access',expiry:Date.now()+60000}))");page.reload();expect(page.locator('#connection')).to_have_text('Connected');check(page.locator('#quality').input_value()=='sketch','legacy V1 Nano key is preserved, no auto-upgrade')

 page.locator('#connect').click();expect(page.locator('#connection')).to_have_text('Not connected');check(page.evaluate("sessionStorage.getItem('strokelab.v1.token')===null"),'disconnect clears key')
 mobile=context.new_page();mobile.set_viewport_size({'width':390,'height':844});mobile.goto(url);expect(mobile.locator('#state')).to_have_text('Sample · complete');check(mobile.evaluate('document.documentElement.scrollWidth===innerWidth'),'mobile no horizontal overflow');mobile.screenshot(path=str(root/'strokelab-mobile.png'),full_page=True);mobile.locator('#sample').click();mobile.wait_for_timeout(700);check(mobile.locator('#canvas').evaluate('c=>{const r=c.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}'),'mobile sample scrolls painting into view');mobile.locator('#play').click()
 mobile.locator('#connect').click();mobile.wait_for_url('https://enter.pollinations.ai/authorize?**');auth.pop('token_request',None);mobile.goto(url+'?code=mockcode&state=wrong');expect(mobile.locator('#message')).to_contain_text('could not be verified');check('token_request' not in auth,'wrong state rejected before token exchange')
 check(not errors and not bad,'no unexpected JS errors or external requests')
 context.unroute_all(behavior='ignoreErrors'); context.close();browser.close()
print(f'{checks} browser checks passed');server.shutdown()
