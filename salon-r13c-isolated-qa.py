from playwright.sync_api import sync_playwright
from pathlib import Path
import json,traceback,fitz
E=Path('salon-r13c-evidence'); E.mkdir(exist_ok=True); base='http://127.0.0.1:8765/'; results=[];errors=[];blocked=[];writes=[]
def test(name,fn):
 try: fn();results.append([name,'PASS']);print('PASS',name,flush=True)
 except Exception as e:results.append([name,'FAIL',str(e)]);print('FAIL',name,str(e)[:240],flush=True)
def route(r):
 if r.request.method not in ('GET','HEAD'): writes.append([r.request.method,r.request.url]);r.abort()
 elif r.request.url.startswith(base):r.continue_()
 else:blocked.append(r.request.url);r.abort()
with sync_playwright() as pw:
 b=pw.chromium.launch(args=['--no-sandbox']);
 for w in [1440,768,390,320]:
  c=b.new_context(viewport={'width':w,'height':900 if w>700 else 740});c.route('**/*',route);p=c.new_page();p.set_default_timeout(6000);p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto(base+'owner-demo.html');p.locator('#admin-code').fill('1234');p.get_by_role('button',name='開く',exact=True).click();p.locator('#today-count').wait_for();p.wait_for_timeout(120)
  def pop():
   assert p.locator('[data-s13-role]').count()==1;assert p.locator('.demo-side-bottom > :last-child').get_attribute('data-s13-role')=='demo';assert p.locator('.s13-cards').is_hidden();p.locator('[data-s13-role]').click();assert p.locator('.s13-dialog').is_visible();assert p.locator('.s13-card').count()==3
   boxes=[x.bounding_box() for x in p.locator('.s13-card').all()];assert all(x['x']>=0 and x['x']+x['width']<=w+1 for x in boxes),boxes
   assert (abs(boxes[0]['y']-boxes[1]['y'])<2)==(w>620),boxes;p.screenshot(path=str(E/f'popup-{w}.png'));p.keyboard.press('Escape');assert not p.locator('.s13-dialog').is_visible()
  test(f'popup-{w}',pop)
  def tabs():
   for color,target in [('blue','salon-operation-guide-r13c.html'),('yellow','salon-support-print-r13c.html')]:
    p.locator('[data-s13-role]').click()
    with c.expect_page() as pp:p.locator('.s13-'+color).click()
    np=pp.value;np.wait_for_load_state();assert target in np.url and 'role=owner' in np.url;assert np.locator('[data-role=owner]').get_attribute('aria-pressed')=='true';np.locator('#close-tab').click();np.wait_for_event('close',timeout=3000) if not np.is_closed() else None
  test(f'tabs-{w}',tabs)
  def tour():
   p.locator('[data-s13-role]').click();start_y=p.evaluate('scrollY');p.locator('.s13-green').click();p.locator('.s13-tour').wait_for();p.wait_for_timeout(80)
   for i in range(10):
    p.wait_for_timeout(60);assert p.locator('.s13-tour [data-step]').inner_text().startswith(str(i+1)+' /');a=p.locator('.s13-tour').bounding_box();m=p.locator('.s13-mark').bounding_box();assert m and a,(i,a,m);overlap=max(0,min(a['x']+a['width'],m['x']+m['width'])-max(a['x'],m['x']))*max(0,min(a['y']+a['height'],m['y']+m['height'])-max(a['y'],m['y']));assert overlap<1,(i+1,a,m,overlap);assert a['x']>=0 and a['x']+a['width']<=w+1 and a['y']>=0 and a['y']+a['height']<=p.viewport_size['height']+1,(i,a)
    if i==1:p.screenshot(path=str(E/f'tour-{w}.png'))
    p.locator('.s13-tour [data-next]').click()
   assert p.locator('.s13-tour').is_hidden();p.wait_for_timeout(100);assert abs(p.evaluate('scrollY')-start_y)<3,(start_y,p.evaluate('scrollY'))
  test(f'tour-{w}',tour)
  c.close()
 c=b.new_context(viewport={'width':1440,'height':900});c.route('**/*',route);p=c.new_page();p.set_default_timeout(6000);p.on('pageerror',lambda e:errors.append(str(e)))
 for role in ['owner','ipad','admin','staff','customer','check']:
  def guides():
   p.goto(base+'salon-operation-guide-r13c.html?role='+role);assert p.locator('[data-role='+role+']').get_attribute('aria-pressed')=='true';n=p.locator('#toc button').count();assert n>0
   for i in range(n):p.locator('#toc button').nth(i).click();assert p.locator('#article h2').inner_text() in p.locator('#toc button').nth(i).inner_text()
  test('guide-'+role,guides)
  for detail in [False,True]:
   def prints():
    p.goto(base+'salon-support-print-r13c.html?role='+role);p.locator('#detail' if detail else '#quick').click();p.evaluate('window.print=()=>{window.__printed=(window.__printed||0)+1}');p.locator('#print').click();assert p.evaluate('window.__printed')==1;f=E/f'{role}-{ "detail" if detail else "quick"}.pdf';p.pdf(path=str(f),prefer_css_page_size=True,print_background=True);doc=fitz.open(f);assert len(doc)>=1;assert all(abs(pg.rect.width-595)<3 and abs(pg.rect.height-842)<3 for pg in doc);assert detail or len(doc)==1;assert all(len(pg.get_text().strip())>20 for pg in doc);assert 'FAQ' in ''.join(pg.get_text() for pg in doc);doc.close()
   test('print-'+role+('-detail' if detail else '-quick'),prints)
 c.close();b.close()
(E/'qa.json').write_text(json.dumps({'results':results,'errors':errors,'blocked':blocked,'writes':writes},ensure_ascii=False,indent=2));print('TOTAL',len(results),sum(x[1]=='PASS' for x in results),'errors',errors,'writes',writes,flush=True)

if any(x[1]!='PASS' for x in results) or errors or writes or blocked: raise SystemExit(1)
