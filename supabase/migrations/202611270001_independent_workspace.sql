-- 平头哥独立项目基础迁移。仅在新项目执行，不对华宝项目执行。
-- 此迁移提供身份/成员/会话隔离。财务云端写入在后续服务端验收前保持关闭。
begin;
create schema if not exists ptg_private;
revoke all on schema ptg_private from public, anon, authenticated;

create table public.ptg_workspaces (
 id uuid primary key default gen_random_uuid(), name text not null check(length(name) between 1 and 80),
 created_at timestamptz not null default now()
);
create table public.ptg_members (
 workspace_id uuid not null references public.ptg_workspaces(id),
 user_id uuid not null references auth.users(id),
 name text not null check(length(name) between 1 and 80),
 role text not null check(role in ('gm','ops','buyer','sales','field','keeper','acct','cashier')),
 active boolean not null default true, created_at timestamptz not null default now(),
 primary key(workspace_id,user_id)
);
create table public.ptg_channels (
 id uuid primary key default gen_random_uuid(), workspace_id uuid not null references public.ptg_workspaces(id),
 kind text not null check(kind in ('company','group','direct')), name text not null check(length(name)<=100),
 owner_id uuid not null, created_at timestamptz not null default now(),
 unique(workspace_id,id), foreign key(workspace_id,owner_id) references public.ptg_members(workspace_id,user_id)
);
create table public.ptg_channel_members (
 workspace_id uuid not null, channel_id uuid not null, user_id uuid not null, joined_at timestamptz not null default now(),
 primary key(channel_id,user_id), foreign key(workspace_id,channel_id) references public.ptg_channels(workspace_id,id),
 foreign key(workspace_id,user_id) references public.ptg_members(workspace_id,user_id)
);
create table public.ptg_messages (
 id uuid primary key default gen_random_uuid(), workspace_id uuid not null, channel_id uuid not null,
 author_id uuid not null, request_id uuid not null, body text not null check(length(body) between 1 and 10000),
 reply_to uuid, created_at timestamptz not null default now(), recalled_at timestamptz,
 unique(workspace_id,id), unique(workspace_id,author_id,request_id),
 foreign key(workspace_id,channel_id) references public.ptg_channels(workspace_id,id),
 foreign key(workspace_id,author_id) references public.ptg_members(workspace_id,user_id),
 foreign key(workspace_id,reply_to) references public.ptg_messages(workspace_id,id)
);
create index ptg_messages_channel_time on public.ptg_messages(channel_id,created_at,id);
create table public.ptg_reads (
 workspace_id uuid not null, channel_id uuid not null, user_id uuid not null,
 message_id uuid not null, read_at timestamptz not null default now(),
 primary key(channel_id,user_id), foreign key(workspace_id,channel_id) references public.ptg_channels(workspace_id,id),
 foreign key(workspace_id,user_id) references public.ptg_members(workspace_id,user_id),
 foreign key(workspace_id,message_id) references public.ptg_messages(workspace_id,id)
);
create table public.ptg_audit (
 id bigint generated always as identity primary key, workspace_id uuid not null references public.ptg_workspaces(id),
 actor_id uuid not null, action text not null, object_id text not null, detail jsonb not null default '{}',
 created_at timestamptz not null default now()
);
-- Cloud financial records cannot be written through the generic Data API.
-- No permissive catch-all policy or client-supplied batch upsert is provided.
create table public.ptg_business_documents (
 workspace_id uuid not null references public.ptg_workspaces(id), kind text not null,
 id text not null, revision bigint not null default 1, document jsonb not null,
 updated_at timestamptz not null default now(), primary key(workspace_id,kind,id)
);

create function ptg_private.member_role(w uuid) returns text language sql stable security definer set search_path = ''
as $$select m.role from public.ptg_members m where m.workspace_id=w and m.user_id=auth.uid() and m.active$$;
create function ptg_private.in_channel(c uuid) returns boolean language sql stable security definer set search_path = ''
as $$select exists(select 1 from public.ptg_channel_members cm join public.ptg_members m on m.workspace_id=cm.workspace_id and m.user_id=cm.user_id where cm.channel_id=c and cm.user_id=auth.uid() and m.active)$$;
-- Only this narrow schema usage/execute grant is needed by RLS expressions.
grant usage on schema ptg_private to authenticated;
revoke all on function ptg_private.member_role(uuid),ptg_private.in_channel(uuid) from public,anon;
grant execute on function ptg_private.member_role(uuid),ptg_private.in_channel(uuid) to authenticated;

alter table public.ptg_workspaces enable row level security;
alter table public.ptg_members enable row level security;
alter table public.ptg_channels enable row level security;
alter table public.ptg_channel_members enable row level security;
alter table public.ptg_messages enable row level security;
alter table public.ptg_reads enable row level security;
alter table public.ptg_audit enable row level security;
alter table public.ptg_business_documents enable row level security;
revoke all on public.ptg_workspaces,public.ptg_members,public.ptg_channels,public.ptg_channel_members,public.ptg_messages,public.ptg_reads,public.ptg_audit,public.ptg_business_documents from public,anon,authenticated;
grant select on public.ptg_workspaces,public.ptg_members,public.ptg_channels,public.ptg_channel_members,public.ptg_messages,public.ptg_reads,public.ptg_audit to authenticated;
create policy ptg_workspace_read on public.ptg_workspaces for select to authenticated using(ptg_private.member_role(id) is not null);
create policy ptg_member_read on public.ptg_members for select to authenticated using(ptg_private.member_role(workspace_id) is not null);
create policy ptg_channel_read on public.ptg_channels for select to authenticated using(ptg_private.in_channel(id));
create policy ptg_channel_member_read on public.ptg_channel_members for select to authenticated using(ptg_private.in_channel(channel_id));
create policy ptg_message_read on public.ptg_messages for select to authenticated using(ptg_private.in_channel(channel_id));
create policy ptg_reads_read on public.ptg_reads for select to authenticated using(ptg_private.in_channel(channel_id));
create policy ptg_audit_read on public.ptg_audit for select to authenticated using(ptg_private.member_role(workspace_id) in ('gm','acct'));

-- Limit is protected by a database lock, including concurrent account invitations.
create function ptg_private.member_limit() returns trigger language plpgsql security definer set search_path='' as $$
begin
 perform 1 from public.ptg_workspaces where id=new.workspace_id for update;
 if new.active and (select count(*) from public.ptg_members m where m.workspace_id=new.workspace_id and m.active and m.user_id<>new.user_id)>=10 then
  raise exception '最多10个有效账号';
 end if;
 if TG_OP='UPDATE' and (old.workspace_id<>new.workspace_id or old.user_id<>new.user_id) then raise exception '成员身份不可改变'; end if;
 if TG_OP='UPDATE' and old.role='gm' and old.active and (new.role<>'gm' or not new.active)
 and not exists(select 1 from public.ptg_members m where m.workspace_id=old.workspace_id and m.active and m.role='gm' and m.user_id<>old.user_id) then raise exception '至少保留一名有效总经理'; end if;
 return new;
end$$;
revoke all on function ptg_private.member_limit() from public,anon,authenticated;
create trigger ptg_member_limit before insert or update on public.ptg_members for each row execute function ptg_private.member_limit();

create function public.ptg_create_channel(p_workspace uuid,p_kind text,p_name text,p_members uuid[]) returns uuid
language plpgsql security definer set search_path='' as $$
declare c uuid; n int;
begin
 if ptg_private.member_role(p_workspace) is null then raise exception '无工作空间权限';end if;
 if p_kind not in ('group','direct') or length(trim(p_name)) not between 1 and 100 then raise exception '会话信息不正确';end if;
 if not auth.uid()=any(p_members) or cardinality(p_members) not between 2 and 10 then raise exception '会话必须包含本人及其他同事';end if;
 select count(distinct m.user_id) into n from public.ptg_members m where m.workspace_id=p_workspace and m.active and m.user_id=any(p_members);
 if n<>cardinality(p_members) or (p_kind='direct' and n<>2) then raise exception '成员不正确或不属于本公司';end if;
 perform 1 from public.ptg_workspaces where id=p_workspace for update;
 if (select count(*) from public.ptg_channels where workspace_id=p_workspace)>500 then raise exception '会话数量过多';end if;
 if p_kind='direct' then
  select ch.id into c from public.ptg_channels ch where ch.workspace_id=p_workspace and ch.kind='direct'
   and (select array_agg(cm.user_id order by cm.user_id) from public.ptg_channel_members cm where cm.channel_id=ch.id)=(select array_agg(u order by u) from unnest(p_members) u) limit 1;
  if c is not null then return c;end if;
 end if;
 insert into public.ptg_channels(workspace_id,kind,name,owner_id) values(p_workspace,p_kind,trim(p_name),auth.uid()) returning id into c;
 insert into public.ptg_channel_members(workspace_id,channel_id,user_id) select p_workspace,c,u from unnest(p_members) u;
 insert into public.ptg_audit(workspace_id,actor_id,action,object_id) values(p_workspace,auth.uid(),'channel_create',c::text);
 return c;
end$$;

create function public.ptg_send_message(p_channel uuid,p_request uuid,p_body text,p_reply uuid default null) returns uuid
language plpgsql security definer set search_path='' as $$
declare c public.ptg_channels; mid uuid; old public.ptg_messages;
begin
 if not ptg_private.in_channel(p_channel) then raise exception '无会话权限';end if;
 select * into c from public.ptg_channels where id=p_channel;
 if length(trim(p_body)) not between 1 and 10000 or p_request is null then raise exception '消息内容不正确';end if;
 select * into old from public.ptg_messages where workspace_id=c.workspace_id and author_id=auth.uid() and request_id=p_request;
 if found then
  if old.channel_id<>p_channel or old.body<>trim(p_body) or old.reply_to is distinct from p_reply then raise exception '重复请求内容不同';end if;return old.id;
 end if;
 if p_reply is not null and not exists(select 1 from public.ptg_messages where id=p_reply and channel_id=p_channel) then raise exception '引用消息不属于该会话';end if;
 insert into public.ptg_messages(workspace_id,channel_id,author_id,request_id,body,reply_to)
 values(c.workspace_id,c.id,auth.uid(),p_request,trim(p_body),p_reply) returning id into mid;
 return mid;
end$$;

create function public.ptg_mark_read(p_channel uuid,p_message uuid) returns void
language plpgsql security definer set search_path='' as $$
declare msg public.ptg_messages;
begin
 if not ptg_private.in_channel(p_channel) then raise exception '无会话权限';end if;
 select * into msg from public.ptg_messages where id=p_message and channel_id=p_channel;
 if not found then raise exception '消息不属于此会话';end if;
 insert into public.ptg_reads(workspace_id,channel_id,user_id,message_id) values(msg.workspace_id,p_channel,auth.uid(),p_message)
 on conflict(channel_id,user_id) do update set message_id=excluded.message_id,read_at=now()
 where (select m.created_at from public.ptg_messages m where m.id=public.ptg_reads.message_id)<=msg.created_at;
end$$;

create function public.ptg_recall_message(p_message uuid) returns void
language plpgsql security definer set search_path='' as $$
declare msg public.ptg_messages;
begin
 select * into msg from public.ptg_messages where id=p_message for update;
 if not found or msg.author_id<>auth.uid() or not ptg_private.in_channel(msg.channel_id) or msg.created_at<now()-interval '2 minutes' then raise exception '无权撤回或已超时';end if;
 if msg.recalled_at is null then
  update public.ptg_messages set body='[消息已撤回]',recalled_at=now() where id=msg.id;
  insert into public.ptg_audit(workspace_id,actor_id,action,object_id) values(msg.workspace_id,auth.uid(),'message_recall',msg.id::text);
 end if;
end$$;
revoke all on function public.ptg_create_channel(uuid,text,text,uuid[]),public.ptg_send_message(uuid,uuid,text,uuid),public.ptg_mark_read(uuid,uuid),public.ptg_recall_message(uuid) from public,anon;
grant execute on function public.ptg_create_channel(uuid,text,text,uuid[]),public.ptg_send_message(uuid,uuid,text,uuid),public.ptg_mark_read(uuid,uuid),public.ptg_recall_message(uuid) to authenticated;
commit;
