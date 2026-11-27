/* Embedded PostgreSQL checks; no remote connection, no real business data.
   npm install --prefix ../cloud-sql-check @electric-sql/pglite
   node tests/test_cloud_schema.mjs
*/
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const modulePath=process.env.PTG_PGLITE_PATH||path.resolve('../cloud-sql-check/node_modules/@electric-sql/pglite/dist/index.js');
const {PGlite}=await import(pathToFileURL(modulePath));const db=new PGlite();const checks=[];
await db.exec(`create role anon nologin;create role authenticated nologin;create schema auth;create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated,anon;grant execute on function auth.uid() to authenticated,anon;`);
await db.exec(await readFile('supabase/migrations/202611270001_independent_workspace.sql','utf8'));
const W='00000000-0000-0000-0000-000000000001',W2='00000000-0000-0000-0000-000000000002';
const U=i=>`00000000-0000-0000-0001-${String(i).padStart(12,'0')}`;
await db.query('insert into public.ptg_workspaces(id,name) values($1,$2),($3,$4)',[W,'虚构公司A',W2,'虚构公司B']);
for(let i=1;i<=12;i++)await db.query('insert into auth.users(id) values($1)',[U(i)]);
for(let i=1;i<=3;i++)await db.query('insert into public.ptg_members(workspace_id,user_id,name,role) values($1,$2,$3,$4)',[W,U(i),'测试成员'+i,i===1?'gm':'sales']);
await db.query("insert into public.ptg_members(workspace_id,user_id,name,role) values($1,$2,'其他公司成员','gm')",[W2,U(12)]);
async function as(i){await db.exec('reset role');await db.query("select set_config('request.jwt.claim.sub',$1,false)",[i?U(i):'']);await db.exec('set role '+(i?'authenticated':'anon'))}
async function fail(sql,args=[]){let failed=false;try{await db.query(sql,args)}catch(e){failed=true}if(!failed)throw Error('Expected rejection: '+sql)}
async function scalar(sql,args=[]){return Object.values((await db.query(sql,args)).rows[0])[0]}
await as(null);await fail('select * from public.ptg_workspaces');await fail('select public.ptg_create_channel($1,$2,$3,$4)',[W,'group','匿名群',[U(1),U(2)]]);checks.push('匿名不能读取公司或创建会话');
await as(1);if(await scalar('select count(*)::int from public.ptg_workspaces')!==1)throw Error('tenant leak');checks.push('成员只能看到自己公司的工作空间');
await fail("insert into public.ptg_members(workspace_id,user_id,name,role) values($1,$2,'越权','gm')",[W,U(4)]);
await fail("insert into public.ptg_business_documents(workspace_id,kind,id,document) values($1,'fin','FAKE','{}')",[W]);await fail('select * from public.ptg_business_documents');checks.push('客户端不能自提权或绕过服务端直接修改财务单据');
const channel=await scalar('select public.ptg_create_channel($1,$2,$3,$4)',[W,'direct','私聊',[U(1),U(2)]]);
const again=await scalar('select public.ptg_create_channel($1,$2,$3,$4)',[W,'direct','私聊2',[U(2),U(1)]]);if(again!==channel)throw Error('duplicate direct channel');checks.push('相同两人私聊返回同一会话');
await fail('select public.ptg_create_channel($1,$2,$3,$4)',[W,'group','跨公司群',[U(1),U(12)]]);checks.push('不能拉入其他公司的成员');
const request='00000000-0000-0000-0002-000000000001';
const msg=await scalar('select public.ptg_send_message($1,$2,$3)',[channel,request,'云端基础验证']);
const msg2=await scalar('select public.ptg_send_message($1,$2,$3)',[channel,request,'云端基础验证']);if(msg!==msg2)throw Error('idempotency broken');
await fail('select public.ptg_send_message($1,$2,$3)',[channel,request,'同请求篡改内容']);checks.push('重复请求不生成重复消息，篡改同请求内容被拒绝');
await as(3);if(await scalar('select count(*)::int from public.ptg_messages')!==0)throw Error('private chat leak');await fail('select public.ptg_send_message($1,$2,$3)',[channel,request,'偷发']);checks.push('同公司非会话成员不能读写私聊');
await as(12);if(await scalar('select count(*)::int from public.ptg_messages')!==0)throw Error('cross company leak');await fail('select public.ptg_mark_read($1,$2)',[channel,msg]);checks.push('跨公司消息和回执隔离');
await as(2);await db.query('select public.ptg_mark_read($1,$2)',[channel,msg]);await fail('select public.ptg_recall_message($1)',[msg]);checks.push('会话成员可登记本人已读，不能撤回他人消息');
await as(1);await db.query('select public.ptg_recall_message($1)',[msg]);if(await scalar('select body from public.ptg_messages where id=$1',[msg])!=='[消息已撤回]')throw Error('recall failed');
await fail("update public.ptg_audit set action='篡改' where workspace_id=$1",[W]);checks.push('本人限时撤回留审计，审计不可由客户端修改');
await db.exec('reset role');for(let i=4;i<=10;i++)await db.query("insert into public.ptg_members(workspace_id,user_id,name,role) values($1,$2,'测试','sales')",[W,U(i)]);
await fail("insert into public.ptg_members(workspace_id,user_id,name,role) values($1,$2,'超员','sales')",[W,U(11)]);
await fail('update public.ptg_members set active=false where workspace_id=$1 and user_id=$2',[W,U(1)]);checks.push('数据库限制10个有效成员并保留有效总经理');
await db.query('update public.ptg_members set active=false where workspace_id=$1 and user_id=$2',[W,U(2)]);await as(2);
if(await scalar('select count(*)::int from public.ptg_messages')!==0)throw Error('disabled member read leak');await fail('select public.ptg_send_message($1,$2,$3)',[channel,'00000000-0000-0000-0002-000000000002','停用后发送']);checks.push('停用成员立即丧失读写权限');
await db.close();console.log(JSON.stringify({checks,remoteDeployment:false,financialCloudWrites:'blocked pending server transaction implementation'},null,2));
