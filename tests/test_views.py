"""隔离页面/角色/语言与窄屏检查。业务正确性由 test_controls.py 验证。"""
import asyncio,json,subprocess,sys,time
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'验收输出';OUT.mkdir(exist_ok=True)
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(channel='chrome',headless=True);ctx=await b.new_context(viewport={'width':1280,'height':900},locale='zh-CN');await ctx.route('https://**/*',lambda r:r.abort());pg=await ctx.new_page();errors=[];pg.on('pageerror',lambda e:errors.append(str(e)))
  await pg.emulate_media(reduced_motion='reduce');await pg.goto('http://127.0.0.1:8793/web.html');await pg.wait_for_selector('#ptgOwner')
  await pg.evaluate("async()=>{await seedDemo();S.me=DB.get('users','U1');S.lang='zh';LS.set('setupDone',1);tab('home')}")
  views=['home','work','stock','docs','fin','logi','me','report','chat','msgs','att','att_stats','exp','exp_stats','recv_pick','take','po_new','so_new','ship_new','pr_new','sr_new','mgmt','m_users','m_stores','m_products','m_partners','m_settings','m_backup','m_log','controls']
  count=0
  for role in ['gm','ops','buyer','sales','field','keeper','acct','cashier']:
   for lang in ['zh','en']:
    await pg.evaluate("([r,l])=>{S.me={...DB.all('users').find(u=>u.role===r)};S.lang=l}",[role,lang])
    for v in views:
     allowed=await pg.evaluate('v=>!NEED[v]||can(NEED[v])',v)
     await pg.evaluate("v=>{closeSheet(true);S.form=null;S.hist=[];S.params={};S.view=v;render(true)}",v)
     actual=await pg.evaluate('S.view');assert (actual==v)==allowed,(role,lang,v,actual,allowed);count+=1
  for width in [360,390,820,1280]:
   await pg.set_viewport_size({'width':width,'height':844});await pg.evaluate("S.me={...DB.get('users','U1')};S.lang='zh';tab('work')")
   assert await pg.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
   await pg.screenshot(path=str(OUT/f'内控版_工作台_{width}.png'),full_page=True)
  assert not errors,errors
  result={'roleLanguageViewChecks':count,'widths':[360,390,820,1280],'pageErrors':errors};(OUT/'页面验收_v1.1.0.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(result);await b.close()
if __name__=='__main__':
 proc=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port','8793','--no-browser'])
 try:time.sleep(.4);asyncio.run(main())
 finally:proc.terminate()
