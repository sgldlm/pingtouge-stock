"""PWA install/offline checks and Android bridge contracts in isolated browsers.
Native Java is separately compiled and the APK signature/manifest inspected.
This does not claim a physical Android phone test.
"""
import asyncio,base64,json,subprocess,sys,time,tempfile
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'验收输出';OUT.mkdir(exist_ok=True)
async def owner(page):
 await page.wait_for_selector('#ptgOwner');await page.fill('#ptgOwner','移动验收');await page.fill('#ptgPassword','Mobile2026');await page.fill('#ptgConfirm','Mobile2026');await page.click('text=创建并进入');await page.wait_for_selector('.ptg-greeting')
async def main():
 checks=[];errors=[]
 async with async_playwright() as p:
  profile=tempfile.TemporaryDirectory(prefix='ptg-pwa-',dir=ROOT.parent)
  ctx=await p.chromium.launch_persistent_context(profile.name,channel='chrome',headless=True,viewport={'width':390,'height':844},locale='zh-CN');await ctx.route('https://**/*',lambda r:r.abort())
  page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));await page.emulate_media(reduced_motion='reduce')
  await page.goto('http://127.0.0.1:8795/install.html');await page.wait_for_function('navigator.serviceWorker.controller',timeout=30000)
  session=await ctx.new_cdp_session(page);manifest=await session.send('Page.getAppManifest')
  assert not manifest.get('errors'),manifest
  data=json.loads(manifest['data']);assert data['id']=='./' and data['display']=='standalone'
  installability=await session.send('Page.getInstallabilityErrors');assert not installability.get('installabilityErrors'),installability
  assert await page.evaluate("async()=>{const c=await caches.open('ptg-stock-v4');return !!await c.match('vendor/ocr/eng.traineddata.gz')}")
  checks.append('PWA manifest/图标/安装条件及离线OCR资源缓存通过')
  await page.goto('http://127.0.0.1:8795/');await owner(page)
  await ctx.set_offline(True);await page.goto('http://127.0.0.1:8795/?offline-check=4');await page.wait_for_selector('.ptg-greeting')
  assert await page.evaluate('nmP(S.me.name)')=='移动验收'
  await page.evaluate("async()=>{await vehicleScript('codes.min.js','VehicleCodes');const x=await VehicleCodes.QRCode.toDataURL('PTG-OFFLINE');if(!x.startsWith('data:image/png'))throw Error('离线标签组件未运行')}")
  checks.append('离线重开PWA保留账套登录，标签组件离线运行')
  await page.screenshot(path=str(OUT/'PWA_离线运行_390.png'),full_page=True);await ctx.close();profile.cleanup()
  b=await p.chromium.launch(channel='chrome',headless=True)
  native=await b.new_context(viewport={'width':390,'height':844},locale='zh-CN');await native.route('https://**/*',lambda r:r.abort())
  icon=base64.b64encode((ROOT/'www/icon-192.png').read_bytes()).decode()
  await native.add_init_script("""window.ptFiles=[];window.ptLinks=[];window.ptPermission='granted';window.ptCaptureCalls=0;
window.Capacitor={isNativePlatform:()=>true,Plugins:{App:{addListener:async()=>({remove(){}}),getInfo:async()=>({build:'4',version:'1.2.1'}),exitApp:async()=>{}},PingtougeNative:{checkPerms:async()=>({location:ptPermission,camera:ptPermission,microphone:ptPermission}),requestPerms:async()=>({location:ptPermission,camera:ptPermission,microphone:ptPermission}),saveFile:async o=>{ptFiles.push(o);return{saved:true}},capturePhoto:async()=>{ptCaptureCalls++;return{dataUrl:'data:image/png;base64,"""+icon+"""'}},getLocation:async()=>({lat:5.6,lng:-0.2,acc:20}),openLink:async o=>ptLinks.push(o),printHtml:async o=>{window.ptPrinted=o},findPrinters:async()=>({printers:[]})}}};""")
  np=await native.new_page();np.on('pageerror',lambda e:errors.append(str(e)));await np.emulate_media(reduced_motion='reduce');await np.goto('http://127.0.0.1:8795/');await owner(np)
  await np.evaluate('bkDown()');await np.wait_for_function('ptFiles.length===1')
  backup=await np.evaluate("()=>JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(ptFiles[0].data),c=>c.charCodeAt(0))).replace(/^\\uFEFF/,''))")
  assert backup['app']=='pingtouge-stock' and 'data' in backup
  assert all('pw' not in x for x in backup['data']['users'])
  await np.evaluate("()=>downloadBlob('验收.xlsx',xlsxBlob([{name:'表',head:['商品','数量'],rows:[['测试',1]]}]))")
  await np.wait_for_function('ptFiles.length===2');assert await np.evaluate("atob(ptFiles[1].data).startsWith('PK')")
  checks.append('安卓导出JSON和XLSX走系统保存接口，备份不含密码')
  await np.evaluate('async()=>{await pickImage2(640,p=>window.ptPhoto=p,true)}');await np.wait_for_function('window.ptPhoto')
  assert await np.evaluate("ptPhoto.startsWith('data:image/jpeg')")
  await np.evaluate("async()=>{ptPermission='denied';window.ptDeniedCallback=false;await pickImage2(640,()=>ptDeniedCallback=true,true)}")
  assert await np.evaluate('ptCaptureCalls===1&&!ptDeniedCallback');checks.append('原生拍照压缩接口及拒绝权限不调用相机')
  await np.evaluate("async()=>{ptPermission='granted';S.chId=CH_ALL;await chLoc();await openExt('https://wa.me/233123456789')}")
  assert await np.evaluate('DB.all("msg").at(-1).loc.acc')==20
  assert await np.evaluate('ptLinks.at(-1).url')=='https://wa.me/233123456789'
  await np.evaluate('prnTest()');assert await np.evaluate('ptPrinted.html.includes("Printer test OK")')
  checks.append('原生定位保留精度、外链及系统打印接口适配')
  assert not errors,errors
  result={'checks':checks,'pageErrors':errors,'nativeVerification':'JavaScript bridge contracts; APK signature and manifest checked separately; no physical device attached','cloudReady':False}
  (OUT/'手机安装验收_v1.2.1.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False));await b.close()
if __name__=='__main__':
 proc=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port','8795','--no-browser'])
 try:time.sleep(.4);asyncio.run(main())
 finally:proc.terminate()
