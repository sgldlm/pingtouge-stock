"""隔离浏览器内的内控与资金/库存端到端回归，不读取真实浏览器账套。"""
import asyncio,json,subprocess,sys,time
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'验收输出';OUT.mkdir(exist_ok=True)
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel='chrome',headless=True)
  context=await browser.new_context(viewport={'width':1280,'height':900},locale='zh-CN')
  await context.route('https://**/*',lambda r:r.abort())
  page=await context.new_page();errors=[];checks=[]
  await page.emulate_media(reduced_motion='reduce')
  page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto('http://127.0.0.1:8792/web.html');await page.wait_for_selector('#ptgOwner')
  await page.fill('#ptgOwner','验收管理员');await page.fill('#ptgPassword','Admin2026');await page.fill('#ptgConfirm','Admin2026');await page.click('text=创建并进入');await page.wait_for_selector('.ptg-greeting')
  checks.append('首次创建独立管理员可运行')
  # Opening stock is an independently reviewed count, not an editable product quantity.
  await page.evaluate("async()=>{for(const r of ['keeper','acct'])await saveAccount({code:ROLES[r].code,role:r,name:r,wh:'W1',active:true},'Opening2026'+r);S.ep={code:'OPEN-001',n:{zh:'期初商品',en:'Opening item'},unit:{zh:'件',en:'pc'},cost:5,price:10,min:0,max:0,batch:false,cat:{zh:'',en:''}};S.epOpen={W1:10};await prodSave()}")
  assert await page.evaluate('DB.all("products").length')==0
  await page.evaluate("async()=>{S.epOpen={};await prodSave();S.me={...DB.all('users').find(u=>u.role==='keeper')};S.form=null;tab('take');ctLoadCount();S.form.items[0].real=10;S.form.note='开账前已现场盘点十件';await saveTake();window.openingCount=DB.all('counts')[0].id;S.me={...DB.all('users').find(u=>u.role==='acct')};await tkReview(openingCount,true);S.me={...DB.all('users').find(u=>u.role==='gm')};await tkReview(openingCount,true)}")
  assert await page.evaluate('DB.all("moves")[0].type')=='init'
  assert await page.evaluate('DB.all("moves")[0].costValue')==50
  assert await page.evaluate('ctPeriodStats().profit')==0
  checks.append('期初数量不能从商品维护绕过审批；库管盘点→会计复核→总经理批准，期初入账不虚增利润')
  await page.evaluate("""async()=>{
   const d={};KINDS.forEach(k=>d[k]=[]);d.settings=[{id:'app',base:'GHS',co:{zh:'内控验收公司',en:'Control Test'},expLimit:1000,plan:{limit:1}}];
   d.wh=[{id:'W1',n:{zh:'主仓',en:'Main'}}];d.products=[{id:'P1',code:'P001',n:{zh:'商品',en:'Item'},unit:{zh:'件',en:'pc'},cost:10,price:20,min:1,max:200,batch:false}];
   d.partners=[{id:'S1',type:'sup',n:{zh:'供应商',en:'Supplier'}},{id:'C1',type:'cus',n:{zh:'客户',en:'Customer'},creditEnabled:true,creditLimit:1000,creditDays:30}];
   for(const [i,r] of ['gm','buyer','sales','keeper','acct','cashier','field','ops'].entries())d.users.push({id:'U'+(i+1),role:r,code:ROLES[r].code,name:{zh:r,en:r},wh:'W1',active:true,pw:await pwHash('U'+(i+1),'Test2026')});
   d.moves=[{id:'M0',pid:'P1',wh:'W1',qty:100,uc:10,costValue:1000,type:'init',t:Date.now()-100000,by:'U1'}];
   DB.d=d;DB.outbox=[];DB.ver++;DB.save(true);S.lang='zh';S.me={...d.users[0]};LS.set('setupDone',1);tab('home');
  }""")
  async def role(r):await page.evaluate("r=>{S.me={...DB.all('users').find(u=>u.role===r)};S.form=null;S.hist=[];closeSheet(true)}",r)
  async def ev(js,arg=None):return await page.evaluate(js,arg)
  async def blocked(js,arg=None):
   before=await ev('JSON.stringify(DB.d)');await ev(js,arg);assert await ev('CT.lastError'),js;assert await ev('JSON.stringify(DB.d)')==before,js
  # Procurement needs independent approval; stale receipts cannot be executed twice.
  await role('buyer');await ev("async()=>{S.form={kind:'po',sup:'S1',wh:'W1',items:[{pid:'P1',qty:10,price:12}],fees:[],note:'采购验收'};await savePO('ordered')}")
  po=await ev('S.params.id');assert await ev('id=>DB.get("po",id).status',po)=='pending'
  await blocked('id=>ctApprovePurchase(id)',po)
  await role('keeper');await ev("id=>{S.form=null;go('recv',{id})}",po);await blocked('()=>doRecv()')
  await role('gm');await ev('id=>ctApprovePurchase(id)',po)
  await role('keeper');await ev("id=>{S.form=null;go('recv',{id})}",po);form=await ev('CT.copy(S.form)');await ev('()=>doRecv()')
  assert await ev('qtyOf("P1","W1")')==110
  await ev('f=>S.form=f',form);await blocked('()=>doRecv()')
  checks.append('采购独立审批、审批前禁收货、实收入库及重复入库拦截')
  # Sales receipt, verification and warehouse custody are separate.
  await role('sales');await ev("async()=>{S.form={kind:'so',cus:'C1',wh:'W1',pay:'cash',items:[{pid:'P1',qty:2,price:20}],note:''};await saveSO('submitted')}")
  so=await ev('S.params.id')
  await role('keeper');await blocked('id=>doShip(id)',so)
  await role('acct');await blocked('id=>soFinOk(id)',so)
  await role('cashier');await ev('id=>arSheet(id)',so);await page.fill('#rcA','40');await page.fill('#rcN','RECEIPT-001');await ev('id=>finRecv(id)',so)
  receipt=await ev('DB.all("fin").find(f=>f.type==="rcv").id')
  assert await ev('id=>arOf(DB.get("so",id)).got',so)==0
  assert await ev('ctCashBalance("cash")')==0
  await blocked('([fid,id])=>finVerify(fid,id)',[receipt,so])
  await role('acct');await ev('([fid,id])=>finVerify(fid,id)',[receipt,so]);await ev('id=>soFinOk(id)',so)
  await role('gm');await blocked('id=>doShip(id)',so)
  await role('keeper');await ev('id=>shipSheet(id)',so);await ev('id=>doShip(id)',so)
  assert await ev('qtyOf("P1","W1")')==108
  await blocked('id=>doShip(id)',so)
  cost=await ev('ctPeriodStats().cogs');assert abs(cost-20.36)<.001
  checks.append('出纳登记→会计独立复核→销售放行→仓管出库；待核对不作到账，禁止越权与重复出库')
  # Submitted, rejected and unshipped sales must not inflate management revenue.
  await role('sales');await ev("async()=>{S.form={kind:'so',cus:'C1',wh:'W1',pay:'credit',items:[{pid:'P1',qty:5,price:20}]};await saveSO('submitted')}")
  credit=await ev('S.params.id');assert await ev('ctPeriodStats().revenue')==40
  await role('acct');await ev('id=>soFin(id)',credit);await ev('id=>soFinOk(id)',credit)
  await role('sales');await blocked('id=>soGmOk(id)',credit)
  await role('gm');await ev("id=>{openSheet('<input id=\"sgN\" value=\"信用审核通过\">');return soGmOk(id)}",credit)
  assert await ev('id=>DB.get("so",id).status',credit)=='approved'
  assert await ev('ctPeriodStats().revenue')==40
  checks.append('赊销额度与独立审批；未出库订单不计销售收入')
  # Return reconciles inventory, revenue, receivable and actual customer refund.
  await role('sales');await ev("id=>{go('sr_new',{so:id});S.form.lines[0].qty=1;S.form.reason='客户多订';return doSR()}",so)
  sr=await ev('DB.all("sr")[0].id');await role('keeper');await ev('id=>retExec("sr",id)',sr)
  assert await ev('id=>arOf(DB.get("so",id)).credit',so)==20
  assert await ev('ctPeriodStats().revenue')==20
  await role('acct');await ev('id=>ctRefundRequest("customer_refund",id)',so);await page.fill('#ctRefundNote','退回多订货款给客户');await ev('id=>ctSaveRefund(id)',so)
  refund=await ev('DB.all("fin").find(f=>f.refKind==="customer_refund").id')
  await role('gm');await ev('id=>ctFinanceAction(id)',refund);await ev('id=>ctExecuteFinance(id)',refund)
  await role('cashier');await ev('id=>ctFinanceAction(id)',refund);await page.fill('#ctReference','REFUND-001');await ev('id=>ctExecuteFinance(id)',refund)
  assert await ev('id=>arOf(DB.get("so",id)).credit',so)==0
  assert await ev('ctCashBalance("cash")')==20
  checks.append('销售退货同时回转库存成本和收入；客户退款审批、付款及资金余额对应')
  # Opening bank balance, approved purchase payment, supplier refund.
  await role('acct');await ev('()=>ctOpening()');await page.select_option('#ctMethod','bank');await page.fill('#ctOpeningAmount','1000');await page.fill('#ctReference','银行对账单');await ev('()=>ctSaveOpening()')
  opening=await ev('DB.all("fin").find(f=>f.refKind==="open").id');await role('gm');await ev('id=>ctFinanceAction(id)',opening);await ev('id=>ctExecuteFinance(id)',opening)
  await role('acct');await ev('id=>payReqSheet(id)',po);await page.fill('#pqA','120');await page.fill('#pqN','采购已验收入库货款');await ev('id=>payReqSave(id,"")',po)
  payment=await ev('DB.all("fin").find(f=>f.refKind==="po"&&f.type==="pay").id')
  await role('gm');await ev('id=>payGm(id)',payment);await ev('id=>payGmDo(id,true)',payment)
  await blocked('id=>finPay(id)',payment)
  await role('cashier');await ev('id=>finPaySheet(id)',payment);await page.fill('#pyN','BANK-001');await ev('id=>finPay(id)',payment)
  assert await ev('ctCashBalance("bank")')==880
  await blocked('id=>finPay(id)',payment)
  await role('buyer');await ev("id=>{go('pr_new',{grn:DB.all('grn').find(g=>g.po===id).id});S.form.lines[0].qty=2;S.form.reason='质量不合格';return doPR()}",po)
  pr=await ev('DB.all("pr")[0].id');await role('keeper');await ev('id=>retExec("pr",id)',pr)
  assert await ev('id=>apOf(DB.get("po",id)).credit',po)==24
  await role('cashier');await ev('id=>ctSupplierRefund(id)',po);await page.select_option('#ctMethod','bank');await page.fill('#ctReference','SUPPLIER-REFUND-001');await ev('id=>ctSaveSupplierRefund(id)',po)
  supplierRefund=await ev('DB.all("fin").find(f=>f.type==="supplier_refund").id');assert await ev('ctCashBalance("bank")')==880
  await role('acct');await ev('id=>ctFinanceAction(id)',supplierRefund);await ev('id=>ctExecuteFinance(id)',supplierRefund)
  assert await ev('ctCashBalance("bank")')==904
  assert await ev('id=>apOf(DB.get("po",id)).credit',po)==0
  checks.append('期初资金独立批准、采购付款三岗位分离、付款防重与供应商退款闭环')
  # Expense approval, booking and payment reconcile with the same cash book.
  await role('gm');await ev("async()=>{S.ex={cat:'office',amt:50,note:'办公耗材无票，向文具店采购纸张',photo:'',thumb:'',special:false};await expSave()}")
  expense=await ev('DB.all("exp")[0].id')
  await ev('id=>expView(id)',expense);await blocked('id=>expDo(id,true)',expense)
  await role('ops');await ev('id=>expView(id)',expense);await ev('id=>expDo(id,true)',expense)
  await role('acct');await ev('id=>expView(id)',expense);await ev('id=>expDo(id,true)',expense)
  await role('cashier');await ev('id=>expView(id)',expense);await page.fill('#exN','EXPENSE-001')
  await blocked('id=>expDo(id,true)',expense)  # Cash account has only 20.
  await ev('id=>expView(id)',expense);await page.click('#sheet .chip[data-m="bank"]');await page.fill('#exN','EXPENSE-001');await ev('id=>expDo(id,true)',expense)
  assert await ev('ctCashBalance("bank")')==854
  assert await ev('ctPeriodStats().opex')==50
  expensePayment=await ev('DB.all("fin").find(f=>f.refKind==="exp").id')
  await role('acct');await ev('id=>ctReversal(id)',expensePayment);await page.fill('#ctReason','付款登记错误，已核对银行流水');await ev('id=>ctSaveReversal(id)',expensePayment)
  reversal=await ev('DB.all("fin").find(f=>f.type==="reversal").id')
  await role('gm');await ev('id=>ctFinanceAction(id)',reversal);await ev('id=>ctExecuteFinance(id)',reversal)
  assert await ev('ctCashBalance("bank")')==904
  assert await ev('id=>DB.get("exp",id).status',expense)=='booked'
  checks.append('报销禁止自批；独立主管批准→会计入账→出纳付款；账户余额不足拦截；受控冲销保留原记录')
  # Concurrent tabs cannot ship the same approved order twice.
  await role('keeper');await ev('id=>shipSheet(id)',credit)
  other=await context.new_page();other.on('pageerror',lambda e:errors.append(str(e)))
  await other.goto('http://127.0.0.1:8792/web.html');await other.wait_for_function('typeof CT!=="undefined"')
  await other.evaluate("id=>{DB.load();S.me={...DB.all('users').find(u=>u.role==='keeper')};S.lang='zh';shipSheet(id)}",credit)
  await asyncio.gather(ev('id=>doShip(id)',credit),other.evaluate('id=>doShip(id)',credit))
  await ev('()=>CT.refresh()');assert await ev('id=>DB.all("moves").filter(m=>m.type==="so_out"&&m.ref===id).reduce((a,m)=>a-m.qty,0)',credit)==5
  await other.close();checks.append('两个窗口同时执行同一出库，仅成功扣库一次')
  # A third-party landed cost is payable separately, capitalized once.
  await role('buyer');await ev("async()=>{S.form={kind:'po',sup:'S1',wh:'W1',items:[{pid:'P1',qty:2,price:10}],fees:[{k:'freight',amt:5,n:'独立承运商费用',payTo:'separate',partner:'S1'}]};await savePO('ordered')}")
  feePO=await ev('S.params.id');assert await ev('id=>docTotal(DB.get("po",id))',feePO)==20
  await role('gm');await ev('id=>ctApprovePurchase(id)',feePO)
  await role('keeper');await ev("id=>{S.form=null;go('recv',{id});return doRecv()}",feePO)
  await role('acct');await ev('id=>ctFeeRequest(id,0)',feePO);await page.fill('#ctFeeNote','承运商已送达，按运费单结算');await ev('id=>ctSaveFeeRequest(id,0)',feePO)
  feePayment=await ev('DB.all("fin").find(f=>f.refKind==="po_fee").id')
  await role('gm');await ev('id=>ctFinanceAction(id)',feePayment);await ev('id=>ctExecuteFinance(id)',feePayment)
  await role('cashier');await ev('id=>ctFinanceAction(id)',feePayment);await page.select_option('#ctMethod','bank');await page.fill('#ctReference','FREIGHT-001');await ev('id=>ctExecuteFinance(id)',feePayment)
  assert await ev('ctCashBalance("bank")')==899
  assert await ev('id=>ctFeeBalance(DB.get("po",id),0).free',feePO)==0
  checks.append('第三方到岸费用不并入采购供应商应付，单独审批付款，库存成本只资本化一次')
  # Batch-aware FEFO shipment, return allocation and stock count.
  await role('buyer');await ev("async()=>{S.ep={code:'BATCH-001',n:{zh:'批次商品',en:'Batch item'},unit:{zh:'件',en:'pc'},cost:10,price:30,min:0,max:100,batch:true,cat:{zh:'',en:''}};S.epOpen={};await prodSave()}")
  batchProduct=await ev('DB.all("products").find(p=>p.code==="BATCH-001").id')
  await ev("async pid=>{S.form={kind:'po',sup:'S1',wh:'W1',items:[{pid,qty:5,price:10}],fees:[]};await savePO('ordered')}",batchProduct)
  firstBatchPO=await ev('S.params.id');await role('gm');await ev('id=>ctApprovePurchase(id)',firstBatchPO)
  await role('keeper');await ev("id=>{S.form=null;go('recv',{id});S.form.lines[0].batch='B1';S.form.lines[0].exp='2027-01-01';return doRecv()}",firstBatchPO)
  await role('buyer')
  await ev("async pid=>{S.form={kind:'po',sup:'S1',wh:'W1',items:[{pid,qty:5,price:20}],fees:[]};await savePO('ordered')}",batchProduct)
  batchPO=await ev('S.params.id');await role('gm');await ev('id=>ctApprovePurchase(id)',batchPO)
  await role('keeper');await ev("id=>{S.form=null;go('recv',{id});S.form.lines[0].batch='B2';S.form.lines[0].exp='2028-01-01';return doRecv()}",batchPO)
  await role('sales');await ev("async pid=>{S.form={kind:'so',cus:'C1',wh:'W1',pay:'credit',items:[{pid,qty:7,price:30}]};await saveSO('submitted')}",batchProduct)
  batchSO=await ev('S.params.id');await role('acct');await ev('id=>soFin(id)',batchSO);await ev('id=>soFinOk(id)',batchSO)
  await role('gm');await ev('id=>soGm(id)',batchSO);await ev('id=>soGmOk(id)',batchSO)
  await role('keeper');await ev('id=>shipSheet(id)',batchSO);await ev('id=>doShip(id)',batchSO)
  await role('sales');await ev("id=>{go('sr_new',{so:id});S.form.lines[0].qty=6;S.form.reason='客户多订';return doSR()}",batchSO)
  batchSR=await ev('DB.all("sr").slice(-1)[0].id');await role('keeper');await ev('id=>retExec("sr",id)',batchSR)
  assert await ev('pid=>ctBatchQty(pid,"W1","B1")',batchProduct)==5
  assert await ev('pid=>ctBatchQty(pid,"W1","B2")',batchProduct)==4
  await ev("tab('take');ctLoadCount();S.form.items.forEach(i=>i.real=i.sys);S.form.items.find(i=>i.batch==='B1').real-=1;S.form.note='逐批次复盘确认破损一件'")
  await ev('()=>saveTake()');count=await ev('DB.all("counts").slice(-1)[0].id')
  await role('acct');await ev('id=>tkReview(id,true)',count);await role('gm');await ev('id=>tkReview(id,true)',count)
  assert await ev('pid=>ctBatchQty(pid,"W1","B1")',batchProduct)==4
  assert await ev('pid=>ctBatchQty(pid,"W1","B2")',batchProduct)==4
  await blocked('id=>tkReview(id,true)',count)
  checks.append('按FEFO跨批次出库；退货回原批次；逐批次盘点独立复核终审并防重复改账')
  # Validate all CSV rows before committing, not half-importing bad input.
  await role('buyer');beforeImport=await ev('JSON.stringify(DB.d)')
  async with page.expect_file_chooser() as fc:await ev('()=>upCSV()')
  await (await fc.value).set_files({'name':'invalid.csv','mimeType':'text/csv','buffer':b'code,bar,zh,en,unit,cost,price,min,max\nTEST-1,,A,A,pc,1,2,0,0\nTEST-2,,B,B,pc,-1,2,0,0\n'})
  await page.wait_for_function('CT.lastError.includes("成本")');assert await ev('JSON.stringify(DB.d)')==beforeImport
  checks.append('CSV负数校验失败整批回滚，不产生半份商品资料')
  # Full transaction rolls back if persistence fails.
  await role('sales')
  await ev("window.ctSavedSet=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k==='ptg_db')throw Error('quota test');return ctSavedSet.call(this,k,v)};true")
  await ev("async()=>{S.form={kind:'so',cus:'C1',wh:'W1',items:[{pid:'P1',qty:1,price:20}],pay:'cash'};await saveSO('submitted')}")
  assert await ev('CT.lastError')=='quota test'
  await ev('Storage.prototype.setItem=window.ctSavedSet;true')
  checks.append('持久化失败时单据、库存和审计记录一并回滚')
  # Cost changes do not revalue shipped sales retrospectively.
  before=await ev('ctPeriodStats().cogs');await role('buyer');await ev("async()=>{S.ep={...DB.get('products','P1'),cost:999};S.epOpen={};await prodSave()}")
  assert await ev('ctPeriodStats().cogs')==before
  checks.append('出库成本冻结，修改商品参考价不改变历史销售成本')
  # Internal cash/bank movements do not become revenue or expense.
  beforeProfit=await ev('ctPeriodStats().profit');await role('cashier');await ev('()=>ctTransfer()');await page.select_option('#ctFrom','bank');await page.select_option('#ctTo','momo');await page.fill('#ctTransferAmount','10');await page.fill('#ctReference','INTERNAL-001');await ev('()=>ctSaveTransfer()')
  transfer=await ev('DB.all("fin").find(f=>f.type==="transfer").id');await blocked('id=>ctVerifyTransfer(id)',transfer)
  await role('acct');await ev('id=>ctVerifyTransfer(id)',transfer)
  assert await ev('ctCashBalance("bank")')==889 and await ev('ctCashBalance("momo")')==10
  assert await ev('ctPeriodStats().profit')==beforeProfit
  checks.append('内部资金调拨两端核对，总资金守恒且不计营业收入或运营费用')
  # Reject/resubmit purchase orders; do not let an already-approved payment be reused with a duplicate voucher.
  await role('buyer');await ev("async()=>{S.form={kind:'po',sup:'S1',wh:'W1',items:[{pid:'P1',qty:1,price:10}],fees:[]};await savePO('ordered')}")
  rejectedPO=await ev('S.params.id');await role('gm');await ev('id=>ctRejectPurchase(id)',rejectedPO);await page.fill('#ctPOReject','采购用途需补充说明');await ev('id=>ctSavePORejection(id)',rejectedPO)
  assert await ev('id=>DB.get("po",id).status',rejectedPO)=='rejected'
  await role('buyer');await ev("id=>{go('po_new',{id});S.form.note='补充采购用途说明';return savePO('ordered')}",rejectedPO)
  await role('gm');await ev('id=>ctApprovePurchase(id)',rejectedPO)
  await role('acct');await ev('id=>payReqSheet(id)',rejectedPO);await ev("S.pq.purp='dep'");await page.fill('#pqA','10');await page.fill('#pqN','合同约定的采购预付款');await ev('id=>payReqSave(id,"")',rejectedPO)
  duplicatePayment=await ev('id=>DB.all("fin").find(f=>f.ref===id&&f.refKind==="po").id',rejectedPO)
  await role('gm');await ev('id=>payGm(id)',duplicatePayment);await ev('id=>payGmDo(id,true)',duplicatePayment)
  await role('cashier');await ev('id=>finPaySheet(id)',duplicatePayment);await page.fill('#pyN','BANK-001');await blocked('id=>finPay(id)',duplicatePayment)
  checks.append('采购驳回后修改重审；预付款须明示合同依据；同账户重复付款凭证拦截')
  # Inventory activity during a count invalidates the snapshot, even when the count's own item quantity was not edited.
  await role('keeper');await ev("tab('take');ctLoadCount();S.form.items.forEach(i=>i.real=i.sys);S.form.note='盘点期间冻结业务验证'");await ev('()=>saveTake()')
  staleCount=await ev('DB.all("counts").slice(-1)[0].id')
  await ev("id=>{S.form=null;go('recv',{id});return doRecv()}",rejectedPO)
  await role('acct');await blocked('id=>tkReview(id,true)',staleCount)
  await ev('id=>tkReview(id,false)',staleCount);await page.fill('#ctCountReason','盘点期间发生入库，须重新现场复盘');await ev('id=>ctRejectCount(id)',staleCount)
  checks.append('盘点期间发生真实收货后，旧盘点快照不能直接改账')
  # Oversized returns, NaN quantities and missing credit capacity are blocked without partial writes.
  await role('sales');await ev("id=>{S.form=null;go('sr_new',{so:id});S.form.lines[0].qty=2;S.form.reason='超量退货测试'}",so);await blocked('()=>doSR()')
  await ev("S.form={kind:'so',cus:'C1',wh:'W1',pay:'cash',items:[{pid:'P1',qty:NaN,price:20}]}");await blocked('()=>saveSO("submitted")')
  await role('acct');await ev("()=>CT.perform('test set credit',()=>DB.put('partners',{...DB.get('partners','C1'),creditLimit:1}))")
  await role('sales');await ev("async()=>{S.form={kind:'so',cus:'C1',wh:'W1',pay:'credit',items:[{pid:'P1',qty:1,price:20}]};await saveSO('submitted')}")
  overCredit=await ev('S.params.id');await role('acct');await ev('id=>soFin(id)',overCredit);await blocked('id=>soFinOk(id)',overCredit)
  await ev("()=>CT.perform('test restore credit',()=>DB.put('partners',{...DB.get('partners','C1'),creditLimit:1000}))")
  futureDue=await ev('id=>DB.get("so",id).due',credit)
  await ev("id=>{DB.get('so',id).due=Date.now()-864e5;DB.ver++;DB.save(true)}",credit);await ev('id=>soFin(id)',overCredit);await blocked('id=>soFinOk(id)',overCredit)
  await ev('([id,due])=>{DB.get("so",id).due=due;DB.ver++;DB.save(true)}',[credit,futureDue])
  checks.append('超量退货、非有限数量、超额度及客户逾期赊销均被拦截')
  await role('gm');await ev("async()=>{await saveAccount({code:nextCode('sales'),role:'sales',name:{zh:'销售二',en:'Sales 2'},active:true,wh:'W1'},'Sales2026A');await saveAccount({code:nextCode('sales'),role:'sales',name:{zh:'销售三',en:'Sales 3'},active:true,wh:'W1'},'Sales2026B')}")
  limit=await ev("async()=>{try{await saveAccount({code:nextCode('sales'),role:'sales',name:'Sales 4',active:true,wh:'W1'},'Sales2026C');return false}catch(e){return e.message.includes('10')}}")
  assert limit;checks.append('10个有效账号上限及独立密码校验')
  # Closing is requested by accounting and independently approved by management.
  await role('acct');await ev('()=>ctCloseRequest()');await page.fill('#ctCloseNote','已核对银行、现金、库存及往来余额');await ev('()=>ctSaveCloseRequest()')
  closeId=await ev('DB.all("periods").slice(-1)[0].id');assert closeId
  await blocked('id=>ctApproveClose(id)',closeId)
  await role('gm');await ev('id=>ctApproveClose(id)',closeId)
  assert await ev('!!DB.get("settings","app").closedThrough')
  await role('cashier')
  await blocked("id=>CT.perform('test backdate',()=>DB.put('fin',{type:'rcv',refKind:'so',ref:id,amount:1,method:'cash',note:'BACKDATED',status:'recorded',t:Date.now()-50*864e5}))",credit)
  checks.append('会计申请与总经理独立结账，关闭期间拦截倒填资金记录')
  # The exported backup is complete but cannot be mixed into an occupied ledger.
  await role('gm');await ev("tab('m_backup')")
  async with page.expect_download() as dl:await ev('()=>bkDown()')
  downloaded=await dl.value;backupPath=await downloaded.path();backup=json.loads(Path(backupPath).read_text(encoding='utf-8-sig'))
  assert backup['app']=='pingtouge-stock' and backup['data']['audit']
  assert all('pw' not in u for u in backup['data']['users'])
  oldDB=await ev('JSON.stringify(DB.d)')
  async with page.expect_file_chooser() as fc:await ev('()=>bkUp()')
  await (await fc.value).set_files(backupPath);await page.wait_for_timeout(50)
  assert await ev('JSON.stringify(DB.d)')==oldDB
  # Recover into a brand new browser profile, retaining the new administrator's ability to sign in.
  recovery=await browser.new_context(viewport={'width':390,'height':844},locale='zh-CN');await recovery.route('https://**/*',lambda r:r.abort());rp=await recovery.new_page();rp.on('pageerror',lambda e:errors.append(str(e)))
  await rp.goto('http://127.0.0.1:8792/web.html');await rp.wait_for_selector('#ptgOwner');await rp.fill('#ptgOwner','恢复管理员');await rp.fill('#ptgPassword','Recovery2026');await rp.fill('#ptgConfirm','Recovery2026');await rp.click('text=创建并进入');await rp.wait_for_selector('.ptg-greeting')
  async with rp.expect_file_chooser() as fc:await rp.evaluate('bkUp()')
  await (await fc.value).set_files(backupPath);await rp.wait_for_selector('#ctRestorePassword');await rp.fill('#ctRestorePassword','Recovery2026');await rp.evaluate('ctConfirmRestore()')
  assert await rp.evaluate('DB.all("so").length')==len(backup['data']['so'])
  assert await rp.evaluate('DB.all("audit").length')==len(backup['data']['audit'])+1
  assert await rp.evaluate('DB.all("users").filter(u=>u.active!==false).length')==1
  assert await rp.evaluate('async()=>{const id=S.me.id;logout();await login("Recovery2026",true,"gm",id);return !!S.me}')
  assert await rp.evaluate('ctCashBalance("bank")')==await ev('ctCashBalance("bank")')
  await recovery.close();checks.append('完整备份含审计且不含密码；禁止混账；空白账套预览恢复及新管理员重新登录通过')
  await role('gm');await ev("tab('controls')");await page.screenshot(path=str(OUT/'内控核对_电脑.png'),full_page=True)
  await page.set_viewport_size({'width':390,'height':844})
  await page.screenshot(path=str(OUT/'内控核对_手机.png'),full_page=True)
  await role('keeper');await ev("tab('take');ctLoadCount()")
  assert await ev('document.querySelector("#screen").scrollWidth<=document.querySelector("#screen").clientWidth')
  await page.screenshot(path=str(OUT/'逐批盘点_手机.png'),full_page=True)
  await page.set_viewport_size({'width':1280,'height':900})
  for r in ['gm','buyer','sales','keeper','acct','cashier','field','ops']:
   await role(r)
   for v in ['home','work','stock','docs','fin','report','chat','me','mgmt','controls']:
    await ev("v=>{S.view=v;S.params={};render(true)}",v)
  assert not errors,errors
  result={'checks':checks,'pageErrors':errors,'auditRecords':await ev('DB.all("audit").length'),'balances':await ev('({cash:ctCashBalance("cash"),bank:ctCashBalance("bank")})')}
  (OUT/'内控验收_v1.1.0.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2));await browser.close()
if __name__=='__main__':
 process=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port','8792','--no-browser'])
 try:time.sleep(.4);asyncio.run(main())
 finally:process.terminate()
