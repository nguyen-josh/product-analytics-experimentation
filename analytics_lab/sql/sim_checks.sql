-- One output row per check. Qualifying checkout context may precede assignment.
with valid as (
    select sid, uid, count(*) as n,
           list(event order by ts) as path,
           count(distinct ts) as stamps
    from ev group by sid,uid
), totals as (
    select uid,count(*) as amount,sum(revenue) as gross,sum(contribution) as contribution,
           sum(returned::int) as refunds
    from ledger group by uid
)
select 'invalid assignment' as check_name, count(*) as violations from (
    select uid from assigns group by uid having count(*)<>1 or uid is null
)
union all select 'duplicate customer outcome', count(*)-count(distinct uid) from observed
union all select 'orphan orders', count(*) from ledger anti join assigns using(uid)
union all select 'duplicate transaction', count(*)-count(distinct sid) from ledger
union all select 'orphan events', count(*) from ev anti join assigns using(uid)
union all select 'missing outcomes', count(*) from assigns anti join observed using(uid)
union all select 'broken session path', count(*) from valid
where stamps<>n or n>6 or path<>list_slice(['session_start','view_item','add_to_cart','begin_checkout','purchase','return'],1,n)
union all select 'outcome outside window', count(*) from ev join assigns using(uid)
where (ts<assigned_at and event in ('purchase','return')) or ts>=assigned_at+duration*interval '1 day'
union all select 'orders missing purchase event',count(*) from ledger anti join
    (select * from ev where event='purchase') using(uid,sid,ts)
union all select 'unmatched purchase event',count(*) from
    (select * from ev where event='purchase') anti join ledger using(uid,sid,ts)
union all select 'ledger mismatch',count(*) from observed o left join totals using(uid)
where revenue is null or abs(revenue-coalesce(gross,0))>0.00001 or orders<>coalesce(amount,0)
or returns<>coalesce(refunds,0) or abs(profit+intervention-coalesce(contribution,0))>0.00001
union all select 'assignment and outcome do not match', count(*) from observed anti join assigns using(uid,arm,assigned_at)
union all select 'unmatched return flag',count(*) from ledger l
where returned <> exists(select 1 from ev e where e.sid=l.sid and e.uid=l.uid and e.event='return')
