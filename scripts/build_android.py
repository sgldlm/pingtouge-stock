"""Build this app with its independent private release key. Never prints passwords.

Requires PTG_JAVA_HOME, PTG_ANDROID_SDK and optionally PTG_GRADLE.
Private files: signing/pingtouge-release.p12 and signing/password.txt (gitignored).
The resulting release is copied to www/app for Pages packaging, never into web assets.
"""
from pathlib import Path
import os,subprocess,shutil,sys
ROOT=Path(__file__).resolve().parents[1]
def main():
 env=os.environ.copy();java=Path(env.get('PTG_JAVA_HOME',env.get('JAVA_HOME','')))
 sdk=env.get('PTG_ANDROID_SDK',env.get('ANDROID_HOME',''))
 if not (java/'bin/java.exe').is_file() and not (java/'bin/java').is_file():raise SystemExit('Set PTG_JAVA_HOME to JDK 21')
 if not sdk:raise SystemExit('Set PTG_ANDROID_SDK to Android SDK 36')
 key=ROOT/'signing/pingtouge-release.p12';password=ROOT/'signing/password.txt'
 if not key.is_file() or not password.is_file():raise SystemExit('Independent release signing material is missing; do not replace with a debug/Huabao key.')
 env.update(JAVA_HOME=str(java),ANDROID_HOME=sdk,ANDROID_SDK_ROOT=sdk,PTG_SIGN_STORE=str(key),PTG_SIGN_PASSWORD=password.read_text(encoding='utf-8').strip(),PTG_SIGN_ALIAS='pingtouge-release')
 env['PATH']=str(java/'bin')+os.pathsep+env.get('PATH','')
 subprocess.run([sys.executable,'build.py'],cwd=ROOT,env=env,check=True)
 subprocess.run([sys.executable,'scripts/prepare_mobile.py'],cwd=ROOT,env=env,check=True)
 # Avoid recursively bundling an older APK in the app's public assets.
 subprocess.run(['npx.cmd' if os.name=='nt' else 'npx','cap','sync','android'],cwd=ROOT,env=env,check=True)
 gradle=env.get('PTG_GRADLE',str(ROOT/'android'/('gradlew.bat' if os.name=='nt' else 'gradlew')))
 subprocess.run([gradle,'--no-daemon','assembleRelease'],cwd=ROOT/'android',env=env,check=True)
 apk=ROOT/'android/app/build/outputs/apk/release/app-release.apk'
 if not apk.is_file():raise SystemExit('Release APK was not produced')
 (ROOT/'www/app').mkdir(exist_ok=True);shutil.copy2(apk,ROOT/'www/app/PingtougeStock.apk')
 print('Release APK:',apk.stat().st_size,'bytes')
if __name__=='__main__':main()
