"""Run the actual APK web bundle/OCR in a browser with a mocked Android bridge.
This checks packaged assets, not an Android device or Android Java runtime.
"""
import asyncio,json,subprocess,sys,time,zipfile
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'验收输出';STAGE=ROOT/'work/apk-bundle-test';STAGE.mkdir(parents=True,exist_ok=True)
async def main():
 with zipfile.ZipFile(ROOT/'www/app/PingtougeStock.apk') as z:
  for name in z.namelist():
   if name.startswith('assets/public/') and not name.endswith('/'):
    relative=Path(name[len('assets/public/'):]);target=STAGE/relative
    assert target.resolve().is_relative_to(STAGE.resolve())
    target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(name))
 async with async_playwright() as p:
  b=await p.chromium.launch(channel='chrome',headless=True);ctx=await b.new_context(viewport={'width':390,'height':844},locale='zh-CN');await ctx.route('https://**/*',lambda r:r.abort())
  await ctx.add_init_script("window.Capacitor={isNativePlatform:()=>true,Plugins:{App:{addListener:async()=>({remove(){}}),getInfo:async()=>({build:'4'})},PingtougeNative:{checkPerms:async()=>({location:'granted',camera:'granted',microphone:'granted'})}}}")
  page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));await page.emulate_media(reduced_motion='reduce');await page.goto('http://127.0.0.1:8796/');await page.wait_for_selector('#ptgOwner')
  await page.fill('#ptgOwner','APK资源验收');await page.fill('#ptgPassword','ApkTest2026');await page.fill('#ptgConfirm','ApkTest2026');await page.click('text=创建并进入');await page.wait_for_selector('.ptg-greeting')
  assert await page.evaluate('isNative()')
  await page.evaluate("async()=>{ptVehicleForm();const c=document.createElement('canvas');c.width=1400;c.height=300;const g=c.getContext('2d');g.fillStyle='white';g.fillRect(0,0,c.width,c.height);g.fillStyle='black';g.font='56px Arial';g.fillText('VIN LTEST123456789012',40,130);S.ptVehicle.photo=c.toDataURL();await ptVehicleOCR();if(!$('#ptV_vin').value)throw Error('APK内OCR资源未实际识别')}")
  await page.evaluate("()=>{closeSheet(true);tab('chat')}");await page.screenshot(path=str(OUT/'APK实际资源_390.png'),full_page=True)
  assert not errors,errors
  result={'packagedIndex':'1.2.1/build4','actualApkAssetsLoaded':True,'nativeModelFormat':'uncompressed traineddata','actualPackagedOcrRan':True,'pageErrors':errors,'physicalDeviceTest':False}
  (OUT/'APK实际资源验收_v1.2.1.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False));await b.close()
if __name__=='__main__':
 proc=subprocess.Popen([sys.executable,'-m','http.server','8796','--bind','127.0.0.1','--directory',str(STAGE)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:time.sleep(.4);asyncio.run(main())
 finally:proc.terminate()
