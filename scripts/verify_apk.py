"""Inspect the produced APK, without installing it or exposing signing secrets."""
from pathlib import Path
import os,sys,subprocess,json,hashlib,re,zipfile,gzip
ROOT=Path(__file__).resolve().parents[1]
def main():
 sdk=Path(os.environ['PTG_ANDROID_SDK']);tools=sdk/'build-tools/36.0.0';apk=ROOT/'www/app/PingtougeStock.apk'
 env=os.environ.copy();env['JAVA_HOME']=env.get('PTG_JAVA_HOME',env.get('JAVA_HOME',''));env['PATH']=str(Path(env['JAVA_HOME'])/'bin')+os.pathsep+env.get('PATH','')
 def run(args):
  result=subprocess.run([str(x) for x in args],env=env,capture_output=True,check=True)
  return result.stdout.decode('utf-8',errors='replace')
 signature=run([tools/('apksigner.bat' if os.name=='nt' else 'apksigner'),'verify','--verbose','--print-certs',apk])
 assert 'Verified using v2 scheme (APK Signature Scheme v2): true' in signature
 cert=re.search(r'certificate SHA-256 digest: ([0-9a-f]+)',signature).group(1)
 badging=run([tools/('aapt.exe' if os.name=='nt' else 'aapt'),'dump','badging',apk])
 for token in ["name='com.pingtouge.stock'","versionCode='4'","versionName='1.2.1'","targetSdkVersion:'36'","application-label:'平头哥进销存软件'"]:assert token in badging,token
 assert 'application-debuggable' not in badging
 permissions=re.findall(r"uses-permission: name='([^']+)'",badging)
 assert not any(p.endswith(x) for p in permissions for x in ['READ_CONTACTS','READ_SMS','ACCESS_BACKGROUND_LOCATION','MANAGE_EXTERNAL_STORAGE'])
 with zipfile.ZipFile(apk) as z:
  assert z.testzip() is None
  names=z.namelist();assert not any(n.endswith(('.apk','.p12','.keystore','password.txt','google-services.json')) for n in names)
  html=z.read('assets/public/index.html');assert html==(ROOT/'www/index.html').read_bytes(),'Stale bundled website'
  assert b"APP_VER='1.2.1',APP_BUILD=4" in html and b'PingtougeNative' in html
  for lang in ['eng','chi_sim']:
   assert z.read('assets/public/vendor/ocr/'+lang+'.traineddata')==gzip.decompress((ROOT/'www/vendor/ocr'/f'{lang}.traineddata.gz').read_bytes())
  assert 'assets/public/vendor/ocr/codes.min.js' in names
  config=json.loads(z.read('assets/capacitor.config.json'));assert config['appId']=='com.pingtouge.stock' and not config['server'].get('url')
  assert config['plugins']['SystemBars']['insetsHandling']=='native'
  assert 'assets/public/web.html' not in names
 manifest=run([tools/('aapt.exe' if os.name=='nt' else 'aapt'),'dump','xmltree',apk,'AndroidManifest.xml'])
 assert re.search(r'allowBackup[^\n]*0x0',manifest)
 assert re.search(r'usesCleartextTraffic[^\n]*0x0',manifest)
 assert 'com.chinapaw.stock' not in manifest
 report={'app':'平头哥进销存软件','package':'com.pingtouge.stock','version':'1.2.1','versionCode':4,'bytes':apk.stat().st_size,'sha256':hashlib.sha256(apk.read_bytes()).hexdigest(),'certificateSha256':cert,'releaseSigned':True,'debuggable':False,'privateSigningMaterialIncluded':False,'bundledWebsiteMatches':True,'permissions':permissions,'physicalDeviceTest':False,'cloudReady':False}
 (ROOT/'www/app/apk-info.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 out=ROOT/'验收输出';out.mkdir(exist_ok=True);(out/'APK校验_v1.2.1.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
