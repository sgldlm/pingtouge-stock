import asyncio,json,re,subprocess,sys,time
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'验收输出';OUT.mkdir(exist_ok=True)
URL='http://127.0.0.1:8791/'
async def main():
 async with async_playwright() as pw:
  browser=await pw.chromium.launch(channel='chrome',headless=True)
  ctx=await browser.new_context(viewport={'width':1440,'height':1000},locale='zh-CN',timezone_id='Africa/Accra')
  await ctx.route(re.compile(r'https://.*'),lambda route:route.abort())
  page=await ctx.new_page();errors=[];checks=[]
  await page.emulate_media(reduced_motion='reduce')
  page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto(URL+'web.html');await page.wait_for_selector('#ptgOwner')
  await page.fill('#ptgOwner','验收管理员');await page.fill('#ptgPassword','Pingtouge2026');await page.fill('#ptgConfirm','Pingtouge2026')
  await page.click('button:has-text("创建并进入")');await page.wait_for_selector('.ptg-greeting')
  assert await page.evaluate("S.me.role==='gm'&&DB.all('products').length===0&&DB.all('users').length===1")
  checks.append('首次创建管理员；业务数据为空，无默认通用密码')
  await page.screenshot(path=str(OUT/'平头哥_电脑经营页.png'),full_page=True)
  # Prior app storage and cache are separate on the same origin.
  await page.evaluate("localStorage.setItem('jxc_db','original-sentinel');localStorage.setItem('jxc_sess','old-session')")
  await page.reload();await page.wait_for_selector('.ptg-greeting')
  assert await page.evaluate("S.me.role==='gm'&&localStorage.getItem('jxc_db')==='original-sentinel'")
  checks.append('刷新恢复账号与数据；华宝存储保持原值')
  # Seed fixtures only in this temporary, isolated test browser.
  await page.evaluate("async()=>{await seedDemo();DB.put('settings',{...DB.get('settings','app'),co:{zh:'平头哥示例公司',en:'Pingtouge Demo'}});S.me=DB.get('users','U1');S.lang='zh';LS.set('lang','zh');LS.set('setupDone',1);tab('home')}")
  views=['home','work','stock','docs','fin','logi','me','report','chat','msgs','att','att_view','exp','recv_pick','take','po_new','so_new','ship_new','pr_new','sr_new','mgmt','m_users','m_stores','m_products','m_partners','m_settings','m_backup','m_log']
  views=[v for v in views if await page.evaluate('v=>typeof V[v]===\'function\'',v)]
  count=0
  for role in ['gm','ops','buyer','sales','field','keeper','acct','cashier']:
   for lang in ['zh','en']:
    await page.evaluate("([r,l])=>{S.me=DB.all('users').find(u=>u.role===r);S.lang=l}",[role,lang])
    for view in views:
     allowed=await page.evaluate("v=>!NEED[v]||can(NEED[v])",view)
     await page.evaluate("v=>{S.form=null;S.hist=[];S.params={};S.view=v;render(true)}",view)
     if allowed and await page.evaluate('S.view')!=view:raise AssertionError(f'Unexpected redirect: {role}/{view}')
     if not allowed and await page.evaluate('S.view')==view:raise AssertionError(f'Permission leak: {role}/{view}')
     count+=1
  assert not errors,errors
  print('View checks passed:',count,flush=True)
  checks.append(f'{count}项角色/语言/页面与访问控制检查，无页面脚本错误')
  await page.evaluate("S.lang='zh';S.me=DB.get('users','U1');tab('home')")
  await page.screenshot(path=str(OUT/'平头哥_电脑工作台.png'),full_page=True)
  await page.set_viewport_size({'width':390,'height':844})
  await page.evaluate("tab('work')")
  assert await page.evaluate("document.documentElement.scrollWidth<=390")
  await page.screenshot(path=str(OUT/'平头哥_手机工作台.png'),full_page=True)
  print('Responsive checks passed',flush=True)
  # Cash sale: accountant approval precedes warehouse stock deduction.
  await page.evaluate("S.me=DB.get('users','U3');S.form=null;go('so_new',{add:'P1'})")
  await page.select_option('select.inp >> nth=0','C1')
  await page.evaluate('S.form.items[0].qty=2')
  await page.locator('.bbar button').last.click()
  so=await page.evaluate('S.params.id');assert so
  assert await page.evaluate("id=>DB.get('so',id).status",so)=='submitted'
  q0=await page.evaluate("qtyOf('P1','W1')")
  await page.evaluate("id=>{S.me=DB.get('users','U4');go('so_view',{id})}",so)
  assert not await page.locator('.bbar button:has-text("确认发货")').count()
  await page.evaluate("S.me=DB.get('users','U5');render(false)")
  await page.click('.bbar button:has-text("确认收款")');await page.fill('#sfR','PTG-TEST-001');await page.click('#sheet button:has-text("已收款")')
  assert await page.evaluate("id=>DB.get('so',id).status",so)=='approved'
  await page.evaluate("S.me=DB.get('users','U4');render(false)")
  await page.click('.bbar button:has-text("确认发货")');await page.click('text=确认出库，扣减库存')
  assert await page.evaluate("qtyOf('P1','W1')")==q0-2
  checks.append('销售提交→财务收款审批→仓管出库；库存扣减2，审批前不可发货')
  # Purchase receiving through original UI handlers.
  await page.evaluate("S.form=null;tab('recv_pick')")
  po=await page.evaluate("DB.all('po').find(p=>p.status==='ordered').id")
  await page.evaluate("id=>go('recv',{id})",po)
  before=await page.evaluate("S.form.lines.reduce((s,l)=>s+qtyOf(l.pid,S.form.wh),0)")
  amount=await page.evaluate('S.form.lines.reduce((s,l)=>s+l.qty,0)')
  await page.locator('.bbar button').last.click()
  after=await page.evaluate("id=>DB.get('po',id).items.reduce((s,l)=>s+qtyOf(l.pid,DB.get('po',id).wh),0)",po)
  assert abs(after-before-amount)<.001,(before,amount,after)
  checks.append('采购收货入库，库存按实收数量增加')
  # Export/import uses an app-specific format and excludes password hashes.
  await page.evaluate("S.me=DB.get('users','U1');tab('m_backup')")
  async with page.expect_download() as dl:
   await page.click('button:has-text("下载备份文件")')
  download=await dl.value
  backup=json.loads(Path(await download.path()).read_text(encoding='utf-8-sig'))
  assert backup['app']=='pingtouge-stock'
  assert all('pw' not in u for u in backup['data']['users'])
  old=backup['data']['products'][0];pid=old['id']
  await page.evaluate("id=>{DB.d.products=DB.d.products.filter(p=>p.id!==id);DB.ver++;DB.save(true)}",pid)
  async with page.expect_file_chooser() as fc:
   await page.click('button:has-text("选择备份文件")')
  await (await fc.value).set_files(await download.path())
  await page.wait_for_function('id=>!!DB.get(\'products\',id)',arg=pid)
  checks.append('平头哥专属JSON备份下载及恢复通过，备份不含密码散列')
  # Enforce the small-team limit when creating accounts.
  await page.evaluate("async()=>{while(DB.all('users').filter(u=>u.active!==false).length<10){await saveAccount({code:nextCode('sales'),name:'Sales 2',role:'sales',wh:'W1',active:true},'Sales2026a')}}")
  limit=await page.evaluate("async()=>{try{await saveAccount({code:'333333-3',name:'Sales 4',role:'sales',wh:'W1',active:true},'Sales2026c');return false}catch(e){return /10/.test(e.message)}}")
  assert limit
  checks.append('最多10个有效账号限制通过')
  # Text sends immediately even if translation endpoint is unavailable.
  await page.evaluate("S.me=DB.get('users','U1');tab('chat')")
  await page.fill('#ptgChatSearch','不会存在的会话')
  assert await page.locator('.ptg-conversations .li:visible').count()==0
  await page.fill('#ptgChatSearch','')
  await page.screenshot(path=str(OUT/'平头哥_手机消息列表.png'),full_page=True)
  await page.evaluate("go('chat_room',{ch:CH_ALL})")
  await page.fill('#cIn','平头哥，今天的货已入库。');await page.press('#cIn','Enter')
  assert await page.evaluate("chMsgs(CH_ALL).some(m=>m.text==='平头哥，今天的货已入库。')")
  styles=await page.evaluate("(()=>{const e=$('#cIn'),s=getComputedStyle(e);return {height:e.clientHeight,scroll:e.scrollHeight,line:s.lineHeight,header:$('.hdr').getBoundingClientRect().top}})()")
  assert styles['scroll']==styles['height']
  await page.screenshot(path=str(OUT/'平头哥_手机聊天窗口.png'),full_page=True)
  checks.append('会话搜索、文字消息发送、离线翻译降级、固定单行聊天输入检查通过')
  await page.set_viewport_size({'width':360,'height':740})
  await page.goto(URL+'index.html');await page.wait_for_selector('.ptg-greeting')
  await page.evaluate("tab('work')")
  assert await page.evaluate('document.documentElement.scrollWidth<=360')
  assert await page.locator('.tnav button:visible').count()==4
  checks.append('360px手机入口与390px电脑入口窄屏均无横向溢出，底部4项导航')
  assert await page.evaluate("localStorage.getItem('jxc_db')==='original-sentinel'")
  # PWA identity and generated icons.
  icon=await ctx.new_page();await icon.set_viewport_size({'width':512,'height':512})
  await icon.goto(URL+'logo.svg');await icon.locator('svg').screenshot(path=str(ROOT/'www/icon-512.png'))
  from PIL import Image
  Image.open(ROOT/'www/icon-512.png').resize((192,192)).save(ROOT/'www/icon-192.png')
  assert not errors,errors
  result={'checks':checks,'pageChecks':count,'errors':errors,'limits':['独立云端尚未配置，未验证多人云同步','未做手机真机录音、定位和打印验收'],'chatInput':styles}
  (OUT/'平头哥_本地验收.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
  print(json.dumps(result,ensure_ascii=False,indent=2))
  await browser.close()
process=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port','8791','--no-browser'])
try:
 time.sleep(.5)
 asyncio.run(main())
finally:process.terminate()
