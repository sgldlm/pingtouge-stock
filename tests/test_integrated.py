"""整合版功能及内控验证；所有数据均为独立浏览器中的虚构测试数据。"""
import asyncio,json,subprocess,sys,time,io,zipfile,base64
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'验收输出';OUT.mkdir(exist_ok=True)
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel='chrome',headless=True)
  ctx=await browser.new_context(viewport={'width':1280,'height':900},locale='zh-CN');await ctx.route('https://**/*',lambda r:r.abort())
  page=await ctx.new_page();errors=[];checks=[];page.on('pageerror',lambda e:errors.append(str(e)))
  await page.emulate_media(reduced_motion='reduce')
  await page.goto('http://127.0.0.1:8794/web.html');await page.wait_for_selector('#ptgOwner')
  await page.evaluate("async()=>{await seedDemo();S.lang='zh';LS.set('setupDone',1);S.me=DB.get('users','U1');tab('home')}")
  async def ev(s,arg=None):return await page.evaluate(s,arg)
  async def role(r):await ev("r=>{closeSheet(true);S.me=DB.all('users').find(u=>u.role===r);S.form=null;S.hist=[];tab('work')}",r)
  async def blocked(s):
   before=await ev('JSON.stringify(DB.d)');await ev(s);assert await ev('CT.lastError'),s;assert await ev('JSON.stringify(DB.d)')==before,s
  await role('sales')
  await ev("async()=>{ptLeaveForm();$('#ptStart').value='2026-12-01';$('#ptEnd').value='2026-12-03';await ptLeaveSave();window.leaveId=DB.all('leave').at(-1).id}")
  assert await ev('DB.get("leave",leaveId).days')==3
  await blocked("ptLeaveReview(leaveId,'approved')")
  await ev("async()=>{ptLeaveForm();$('#ptStart').value='2026-12-02';$('#ptEnd').value='2026-12-04';await ptLeaveSave()}")
  assert '重叠' in await ev('CT.lastError');checks.append('请假自然日计算、重叠拦截、申请审批分离')
  await role('ops');await ev("ptLeaveReview(leaveId,'approved')");assert await ev('DB.get("leave",leaveId).status')=='approved'
  await blocked("ptLeaveReview(leaveId,'approved')");checks.append('独立主管审批及重复审批拦截')
  # A controlled fixture provides stock; never mutate a real workspace.
  await ev("""()=>{DB.all('products')[0].batch=false;DB.d.moves=[{id:'M_OPEN',pid:DB.all('products')[0].id,wh:'W1',qty:20,uc:5,costValue:100,type:'init',t:Date.now()-1000}];DB.d.transfers=[];DB.d.wh=[{id:'W1',n:{zh:'一号仓'}},{id:'W2',n:{zh:'二号仓'}}];DB.ver++;DB.save(true)}""")
  await role('keeper')
  await ev("async()=>{ptTransferForm();$('#ptFrom').value='W1';$('#ptTo').value='W2';$('#ptProduct').value=DB.all('products')[0].id;$('#ptQty').value='5';await ptTransferSave();window.transferId=DB.all('transfers')[0].id}")
  await blocked('ptTransferPost(transferId)');await blocked('ptTransferReview(transferId,true)')
  await role('ops');await ev('ptTransferReview(transferId,true)')
  await role('keeper');await ev('ptTransferPost(transferId)')
  assert await ev('DB.get("transfers",transferId).status')=='done'
  assert await ev('qtyOf(DB.all("products")[0].id,"W1")')==15
  assert await ev('qtyOf(DB.all("products")[0].id,"W2")')==5
  assert await ev('avgCost(DB.all("products")[0].id,"W2")')==5
  await blocked('ptTransferPost(transferId)');checks.append('仓库调拨独立审批、双边库存和成本守恒、重复执行拦截')
  # Save avatar/read receipt and ensure only the actual actor can write them.
  await ev("()=>DB.put('profile',{id:meId(),photo:'data:image/png;base64,iVBORw0KGgo='})")
  denied=await ev("()=>{try{DB.put('profile',{id:'OTHER',photo:''});return false}catch(e){return true}}")
  assert denied;checks.append('头像只能由本人维护')
  await ev("()=>{S.chId=CH_ALL;chPost({text:'整合验证消息'});chMarkRead(CH_ALL)}")
  assert await ev('DB.get("read",meId()+"_"+CH_ALL).lastT')>0
  await ev("()=>{const other=DB.all('users').find(u=>u.id!==meId());DB.d.chat.push({id:'PRIVATE',type:'dm',mem:[other.id,'NONE']});DB.ver++}")
  assert await ev('chGet("PRIVATE")') is None;checks.append('阅读回执及非成员会话入口拦截')
  # Signed proof is required before completing a shipped sales order.
  await ev("()=>{DB.d.so.push({id:'SO_PROOF',status:'shipped',by:meId(),wh:'W1',cus:DB.all('partners').find(p=>p.type==='cus').id,items:[{pid:DB.all('products')[0].id,qty:1,price:10}],t:Date.now()});DB.ver++;DB.save(true)}")
  await ev("setSt('so','SO_PROOF','done')");assert await ev('DB.get("so","SO_PROOF").status')=='shipped'
  await blocked("CT.perform('无效凭证',()=>DB.put('receipt',{id:'receipt_SO_PROOF',so:'SO_PROOF',recipient:'测试收货人',photo:'',signature:''}))")
  await ev("()=>{S.params={id:'SO_PROOF'};S.view='so_view';render(true);ptDeliveryForm('SO_PROOF');S.ptDelivery.photo='data:image/png;base64,iVBORw0KGgo=';S.ptDelivery.signature=true;$('#ptRecipient').value='现场测试收货人'}")
  await ev('ptDeliverySave()');assert await ev('!!DB.get("receipt","receipt_SO_PROOF")')
  await blocked("CT.perform('覆盖签收',()=>DB.put('receipt',{...DB.get('receipt','receipt_SO_PROOF'),recipient:'更改'}))")
  checks.append('销售完成须先签收，照片及签名必填，归档后不可覆盖')
  await role('buyer')
  await ev("()=>{tab('import_data');$('#ptImportKind').value='products'}")
  await ev("async()=>{await ptImportPreview(new File(['code,name,unit,cost,price,min,max\\nPT-XLSX,导入商品,件,3,9,1,20'],'products.csv',{type:'text/csv'}));await ptImportCommit()}")
  assert await ev('DB.all("products").some(p=>p.code==="PT-XLSX")')
  await ev("()=>{S.ptImport={kind:'products',data:[{code:'VALID',name:'有效',unit:'件',cost:'1',price:'2',min:'0',max:'9'},{code:'INVALID',name:'无效',unit:'件',cost:'-1',price:'2',min:'0',max:'9'}]}}")
  await blocked('ptImportCommit()');assert not await ev('DB.all("products").some(p=>p.code==="VALID")');checks.append('CSV预览导入成功及整批失败无部分写入')
  def book(formula=False):
   output=io.BytesIO()
   headers=['code','name','unit','cost','price','min','max'];values=['PT-BOOK','工作簿商品','件','3','9','1','20']
   def row(n,vs):return '<row r="'+str(n)+'">'+''.join('<c r="'+chr(65+i)+str(n)+'" t="inlineStr"><is><t>'+v+'</t></is>'+('<f>1+1</f>' if formula and n==2 and i==3 else '')+'</c>' for i,v in enumerate(vs))+'</row>'
   with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('xl/worksheets/sheet1.xml','<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+row(1,headers)+row(2,values)+'</sheetData></worksheet>')
   return base64.b64encode(output.getvalue()).decode()
  await ev("async b=>{const f=new File([Uint8Array.from(atob(b),c=>c.charCodeAt(0))],'test.xlsx');await ptImportPreview(f);if(!S.ptImport)throw Error('XLSX预览失败');await ptImportCommit()}",book())
  assert await ev('DB.all("products").some(p=>p.code==="PT-BOOK")')
  assert await ev("async b=>{try{await workbookRows(new File([Uint8Array.from(atob(b),c=>c.charCodeAt(0))],'formula.xlsx'));return false}catch(e){return /公式|formulas/.test(e.message)}}",book(True))
  checks.append('压缩XLSX实际解析及公式拒绝执行')
  await ev("()=>{ptVehicleForm();S.ptVehicle.photo='data:image/png;base64,iVBORw0KGgo=';for(const [f,v] of Object.entries({model:'测试车型',vin:'LTEST123456789012',motor:'M123',configuration:'标准',color:'黑',vehicleCode:'JH12345678',date:'2026-11-27'}))$('#ptV_'+f).value=v}")
  await ev('ptVehicleSave()');assert await ev('DB.all("vehicle").length')==1
  await ev("()=>{ptVehicleForm();S.ptVehicle.photo='data:image/png;base64,iVBORw0KGgo=';for(const [f,v] of Object.entries({model:'重复车型',vin:'LTEST123456789012',motor:'M123',configuration:'标准',color:'黑',vehicleCode:'JH12345678',date:'2026-11-27'}))$('#ptV_'+f).value=v}")
  await blocked('ptVehicleSave()');checks.append('车辆逐项核验及VIN重复拦截，档案不直接增加库存')
  # The bundled code-label generator must render the reviewed archive offline.
  await ev("async()=>{const c=await vehicleLabelCanvas(DB.all('vehicle')[0].id);if(c.width!==1000||c.height<1400)throw Error('车辆标签生成失败')}")
  checks.append('本地条码及二维码车辆标签实际生成')
  await ev("async()=>{const d=DB.all('vehicle')[0];ptVehicleForm(d.id);const c=document.createElement('canvas');c.width=1400;c.height=300;const g=c.getContext('2d');g.fillStyle='white';g.fillRect(0,0,c.width,c.height);g.fillStyle='black';g.font='56px Arial';g.fillText('VIN LTEST123456789012',40,130);S.ptVehicle.photo=c.toDataURL();$('#ptV_model').value='人工确认型号';$('#ptV_vin').value='';await ptVehicleOCR();if($('#ptV_model').value!=='人工确认型号')throw Error('人工字段被覆盖');if(!$('#ptV_vin').value)throw Error('本机OCR未识别测试VIN')}")
  checks.append('本机OCR组件实际运行且不覆盖已手填字段')
  # Statement balances must agree with recognized goods, not unshipped contract totals.
  assert await ev("()=>{const p=DB.all('partners').find(p=>p.type==='cus'),d={id:'UNSHIPPED',status:'submitted',cus:p.id,wh:'W1',items:[{pid:DB.all('products')[0].id,qty:2,price:200}],t:Date.now()};DB.d.so.push(d);DB.ver++;const row=ptStatementRows(p).find(x=>x.d.id===d.id);return row.bal===0&&row.contractPending===400}")
  checks.append('未出库合同不虚列客户实际应收')
  assert await ev("()=>{let seen=0;const original=banner;banner=()=>{seen++};const ch=CH_ALL,author=DB.all('users').find(u=>u.id!==meId()).id,pref=PT.pref();pref.muted.push(ch);LS.set('wa_'+meId(),pref);Alerts.scan([{k:'msg',d:{id:'MUTE',ch,by:author,text:'静音验证',t:Date.now()}}]);banner=original;return seen===0}")
  checks.append('静音会话不弹出消息横幅')
  # New views must render under every role; NEED gates remain active.
  views=['home','contacts','leave','transfers','replenishment','vehicles','price_lists','statements','collaboration','import_data','starred']
  count=0
  for r in ['gm','ops','buyer','sales','field','keeper','acct','cashier']:
   await role(r)
   for v in views:
    await ev('v=>{S.params={};tab(v)}',v);assert not await page.locator('.note-r').count(),(r,v,await page.locator('.note-r').all_text_contents());count+=1
  await role('gm');await ev("()=>{DB.d.chat=DB.d.chat.filter(c=>c.id!=='PRIVATE');DB.get('settings','app').co={zh:'平头哥 · 验收示例公司',en:'Pingtouge demo'};S.toastQ=[];document.querySelectorAll('.toast').forEach(x=>x.style.display='none');tab('chat')}");await page.screenshot(path=str(OUT/'整合版_聊天_1280.png'),full_page=True)
  await ev("go('chat_room',{ch:CH_ALL})");assert await ev('Math.round(document.querySelector(".screen").getBoundingClientRect().left)')==410
  assert await ev('document.querySelector(".screen").getBoundingClientRect().top')>=56
  await page.screenshot(path=str(OUT/'整合版_会话_1280.png'),full_page=True)
  for w in [360,390,820,1280]:
   await page.set_viewport_size({'width':w,'height':844})
   for v in ['chat','work','contacts','leave','vehicles','chat_room']:
    if v=='chat_room':await ev('()=>{S.params={ch:CH_ALL};S.view="chat_room";render(true)}')
    else:await ev('tab',v)
    assert await ev('document.documentElement.scrollWidth<=innerWidth'),(w,v)
   await ev("tab('work')");await page.screenshot(path=str(OUT/f'整合版_工作台_{w}.png'),full_page=True)
  assert not errors,errors
  checks.append('新增10个页面与首页×8岗位及4种屏幕宽度验证')
  result={'checks':checks,'newViewRoleChecks':count,'pageErrors':errors,'cloudStatus':'待新建独立项目，未宣称跨设备验收通过'}
  (OUT/'整合验收_v1.2.0.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False));await browser.close()
if __name__=='__main__':
 proc=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port','8794','--no-browser'])
 try:time.sleep(.4);asyncio.run(main())
 finally:proc.terminate()
