/* 独立安卓设备适配；PWA继续使用浏览器能力，不混用两端账套。 */
const PTG_SITE='https://sgldlm.github.io/pingtouge-stock/';
const PTG_APK=PTG_SITE+'app/PingtougeStock.apk';
NX=function(){try{return isNative()?window.Capacitor.Plugins.PingtougeNative:null}catch(e){return null}};
// Permissions are requested when the user invokes a device feature.
permAsk=async function(){};
const ptMobilePick=pickImage2;
pickImage2=async function(max,cb,capture){const n=NX();if(!n||!capture)return ptMobilePick(max,cb,capture);try{const st=await nativePerms(['camera']);if(st.camera!=='granted')throw Error('相机权限未允许，请在“我 → 手机权限”中设置');const r=await n.capturePhoto();const blob=await (await fetch(r.dataUrl)).blob();const [photo,thumb]=await Promise.all([resizeImg(blob,max||1000),resizeImg(blob,200)]);cb(await upImg(photo),await upImg(thumb))}catch(e){if(!/CANCELLED/.test(e.message||''))toast(e.message||'拍照未完成',true)}};
const ptMobilePickSingle=pickImage;pickImage=function(max,cb,capture){if(NX()&&capture)return pickImage2(max,photo=>cb(photo),true);return ptMobilePickSingle(max,cb,capture)};
async function ptSaveNativeBlob(name,blob){const n=NX();if(!n)return false;try{const data=await new Promise((ok,no)=>{const reader=new FileReader();reader.onload=()=>ok(String(reader.result).split(',')[1]);reader.onerror=()=>no(Error('文件读取失败'));reader.readAsDataURL(blob)});const r=await n.saveFile({name,mime:blob.type||'application/octet-stream',data});if(r.saved)toast('文件已保存到你选择的位置',false);return true}catch(e){toast(/CANCELLED/.test(e.message||'')?'已取消保存':e.message||'文件保存失败',true);return true}}
const ptMobileBlob=downloadBlob;downloadBlob=async function(name,blob){if(NX())return ptSaveNativeBlob(name,blob);return ptMobileBlob(name,blob)};
const ptMobileFile=downloadFile;downloadFile=async function(name,text,type){if(NX())return ptSaveNativeBlob(name,new Blob(['\uFEFF'+text],{type:type||'text/csv;charset=utf-8'}));return ptMobileFile(name,text,type)};
ptVehicleDownload=async function(id){try{const d=CT.doc('vehicle',id),canvas=await vehicleLabelCanvas(id),blob=await new Promise(ok=>canvas.toBlob(ok,'image/png'));await downloadBlob('平头哥_车辆标签_'+d.vin+'.png',blob)}catch(e){toast(e.message,true)}};
const ptMobileLocation=chLoc;chLoc=async function(){const n=NX();if(!n)return ptMobileLocation();try{const st=await nativePerms(['location']);if(st.location!=='granted')throw Error('定位权限未允许');const p=await n.getLocation({timeout:6000});chPost({loc:{lat:p.lat,lng:p.lng,acc:p.acc,url:gmap(p.lat,p.lng)}})}catch(e){locHelp(e,true)}};
const ptMobileExt=openExt;openExt=function(url){const n=NX();if(n&&/^https:\/\//.test(url))return n.openLink({url}).catch(e=>toast(e.message,true));return ptMobileExt(url)};
const ptMobileUpdate=checkUpdate;
checkUpdate=async function(manual){if(!isNative())return ptMobileUpdate(manual);if(UPD.busy)return;UPD.busy=true;try{const r=await fetch(PTG_SITE+'version.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)throw Error('更新服务暂不可用');const v=await r.json();UPD.remote=v;if(Number(v.build)>APP_BUILD)showUpd(v,'apk');else if(manual)toast('已是最新版本 · v'+APP_VER,false)}catch(e){if(manual)toast('检查更新失败，请检查网络',true)}finally{UPD.busy=false}};
const ptMobilePwaInstall=pwaInstall;
pwaInstall=function(){if(isNative())return toast('当前已是安卓安装版',false);return ptMobilePwaInstall()};
doApk=function(){openExt(PTG_APK)};
updBrowser=function(){if(isNative())return doApk();return ptMobilePwaInstall()};
const ptMobileDoUpdate=doUpdate;doUpdate=function(){if(isNative())return doApk();return ptMobileDoUpdate()};
const ptMobileMe=V.me;V.me=()=>ptMobileMe()+`<div class="pad"><div class="box"><h3>手机安装与备份</h3><p class="sm muted" style="line-height:1.8;margin:12px 0">${isNative()?'安卓 App 自带完整页面，可离线打开；导出时请选择手机中的保存位置。':'PWA由浏览器安装到桌面；首次联网打开后可缓存页面。'}当前仍为本机账套，APK与浏览器/PWA的数据分别保存。换入口前先备份，在独立空白账套恢复。</p><button class="pill" onclick="openExt(PTG_SITE+'install.html')">安装说明与下载</button></div></div>`;
