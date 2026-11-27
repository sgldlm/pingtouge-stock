/* 平头哥独立产品外壳。业务页面继续使用原有权限与单据逻辑。 */
function ptgSetupPage(){return `<div class="ptg-onboard"><img src="${LOGO}" width="72" height="72" alt="平头哥"><h1>平头哥进销存软件</h1><p class="muted">小团队，一起把生意管好。</p><div class="box"><h3>创建本机工作空间</h3><p class="sm muted" style="margin:10px 0 20px;line-height:1.7">本机版数据保存在当前浏览器。多人同步需由管理员接入独立云端。</p><label class="fld">你的姓名<input id="ptgOwner" class="inp" maxlength="40" autocomplete="name" placeholder="输入管理员姓名"></label><label class="fld">登录密码<input id="ptgPassword" class="inp" type="password" autocomplete="new-password" minlength="8" placeholder="至少8位，包含字母和数字"></label><label class="fld">确认密码<input id="ptgConfirm" class="inp" type="password" autocomplete="new-password" placeholder="再次输入密码"></label><div id="ptgSetupError" class="red sm" role="alert"></div><button class="bigbtn" style="width:100%;margin-top:20px" onclick="ptgCreateWorkspace()">创建并进入</button></div><p class="xs muted">独立工作空间 · 最多10个有效账号</p></div>`}
async function ptgCreateWorkspace(){
  const err=$('#ptgSetupError'),name=$('#ptgOwner').value.trim(),pw=$('#ptgPassword').value;
  if(!name){err.textContent='请输入管理员姓名';return}
  if(pw.length<8||!/[a-z]/i.test(pw)||!/[0-9]/.test(pw)){err.textContent='密码至少8位，包含字母和数字';return}
  if(pw!==$('#ptgConfirm').value){err.textContent='两次密码不一致';return}
  const btn=$('.ptg-onboard .bigbtn');btn.disabled=true;
  try{if(DB.cloud||DB.all('users').length)throw new Error('工作空间已创建，请刷新页面');
    const u={id:'U1',code:'111111',role:'gm',name:{zh:name,en:name},wh:'W1',active:true,pw:await pwHash('U1',pw)};
    DB.put('users',u,{local:true});DB.save(true);await login(pw,true,'gm','U1');afterLogin();
  }catch(e){err.textContent=e.message;btn.disabled=false}
}
const ptgMetric=(label,value,icon)=>`<div class="ptg-metric"><span class="muted sm">${ic(icon,17)} ${label}</span><strong data-notr>${value}</strong></div>`;
V.home=()=>{
  const prods=DB.all('products'),orders=DB.all('so'),pending=todoCount()+expTodo();
  const low=prods.filter(p=>['low','out'].includes(stStatus(p,qtyOf(p.id)))).length;
  const recent=DB.all('moves').sort((a,b)=>b.t-a.t).slice(0,6);
  const actions=[can('so')?['cart','销售开单','销售','so_new']:null,can('po')?['in','采购开单','采购','po_new']:null,can('stock')?['box','库存查询','库存','stock']:null,can('_docs')?['doc','单据审批','单据','docs']:null].filter(Boolean);
  return `<div class="ptg-page"><header class="ptg-heading"><div><div class="ptg-eyebrow">${fday(Date.now())} · ${esc(userTitle(S.me))}</div><h1>${L('经营概览','Overview')}</h1></div><button class="syncchip" id="syncChip" onclick="syncSheet()"></button></header><div class="ptg-greeting"><div><h2>${L('你好，','Hello, ')}${esc(nmP(S.me.name))}</h2><p>${L('今天的生意，从这里开始。','Your business day starts here.')}</p></div><img src="${LOGO}" width="52" height="52" alt=""></div>
  <div class="ptg-metrics">${ptgMetric(L('在售商品','Products'),prods.length,'box')}${can('_docs')||can('report')?ptgMetric(L('销售单据','Sales orders'),orders.length,'doc'):''}${ptgMetric(L('待处理','Pending'),pending,'clock')}${can('stock')?ptgMetric(L('库存预警','Stock alerts'),low,'alert'):''}</div>
  <section><div class="ptg-section-title"><h3>${L('常用功能','Quick actions')}</h3><button onclick="tab('work')">${L('全部','All')} ›</button></div><div class="ptg-actions">${actions.map(([icn,label,en,v])=>`<button onclick="go('${v}')"><span>${ic(icn,24)}</span><b>${L(label,en)}</b>${ic('chev',16)}</button>`).join('')}</div></section>
  ${S.me.role==='gm'?setupBox():''}
  <section><div class="ptg-section-title"><h3>${L('最近出入库','Recent movements')}</h3>${can('report')?`<button onclick="go('report')">${L('查看报表','Reports')} ›</button>`:''}</div><div class="ptg-list">${recent.map(mvRow).join('')||`<div class="ptg-empty">${ic('box',36)}<b>${L('还没有出入库记录','No movements yet')}</b><span>${L('添加商品并完成入库后，记录会显示在这里','Movements appear after receiving stock')}</span></div>`}</div></section>
  <div class="ptg-mode">${DB.cloud?L('公司云端 · 团队数据同步','Company cloud · shared data'):L('独立本机版 · 尚未连接多人云端','Local edition · team cloud not connected')}</div></div>`;
};
const ptgBaseChat=V.chat;
V.chat=()=>ptgBaseChat().replace('<div class="box" style="margin-top:12px;padding:4px 16px">',`<div class="ptg-search">${ic('search',17)}<input id="ptgChatSearch" placeholder="${L('搜索会话或同事','Search chats or colleagues')}" oninput="ptgFilterChats(this.value)"></div><div class="box ptg-conversations" style="margin-top:12px;padding:4px 16px">`);
function ptgFilterChats(value){const query=value.trim().toLocaleLowerCase();$$('#screen .li').forEach(el=>el.hidden=!!query&&!el.textContent.toLocaleLowerCase().includes(query))}
const ptgBaseTopBars=topBars;
topBars=function(){return (S.storageError?'<div class="offbar" style="color:#b42318;background:#fff1f0">本机空间不足，最新修改尚未保存，请立即导出备份。</div>':'')+ptgBaseTopBars()};
// A separate PWA has no link to the old app's APK.
doApk=function(){pwaInstall()};
updBrowser=function(){pwaInstall()};
const ptgBasePwaInstall=pwaInstall;
pwaInstall=function(){ptgBasePwaInstall();$$('#sheet button').filter(b=>/doApk/.test(b.getAttribute('onclick')||'')).forEach(b=>b.remove())};
