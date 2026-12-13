-- The export has one row per event, with item arrays still nested.
create table ga4.events as
select row_number() over () as event_id, strptime(event_date, '%Y%m%d')::date as event_day,
       make_timestamp(event_timestamp::bigint) as ts, event_name,
       nullif(trim(user_pseudo_id), '') as uid, nullif(trim(ga_session_id),'') as sid,
       coalesce(device,'Unknown') as device, coalesce(medium,'Unknown') as medium,
       case when transaction_id not in ('(not set)','<Other>','(data deleted)','')
            then transaction_id end as order_id,
       revenue_usd::double as revenue, items_json::json as items
from ga4.raw;

-- Invalid session keys remain available for audit. A repeated id across users
-- is ambiguous, so quarantine all such transactions, not an arbitrary owner.
create table ga4.orders as
with purchases as (
    select *, count(distinct uid) over (partition by order_id) as owners
    from ga4.events where event_name = 'purchase' and order_id is not null
)
select order_id, uid, sid, event_id, ts, revenue
from purchases where uid is not null and sid is not null and owners = 1
qualify row_number() over (partition by order_id order by ts, event_id) = 1;

create table ga4.items as
select e.event_id, i.item_id, i.item_name, i.quantity, i.item_revenue_in_usd as revenue
from ga4.events e,
unnest(from_json(e.items, '[{"item_id":"VARCHAR","item_name":"VARCHAR","quantity":"BIGINT","item_revenue_in_usd":"DOUBLE"}]')) u(i)
where e.event_name in ('view_item','add_to_cart','purchase');

create table ga4.products as
select coalesce(item_id, item_name) as product, any_value(item_name) as name,
       countif(event_name = 'view_item') as views, countif(event_name = 'add_to_cart') as adds,
       sum(quantity) filter (where o.order_id is not null) as units,
       sum(i.revenue) filter (where o.order_id is not null) as revenue
from ga4.items i join ga4.events e using(event_id)
left join ga4.orders o using(event_id)
where e.uid is not null and e.sid is not null group by 1;

-- Greedy earliest valid successor handles repeated and out-of-order steps.
create table ga4.sessions as
with base as (
    select uid,sid, min(ts) as started, max(ts) as ended, min(event_day) as day,
           first(device order by ts,event_id) as device,
           first(medium order by ts,event_id) as medium,
           countif(event_name='view_item') as views,
           min(ts) filter(where event_name='view_item') as viewed,
           bool_or(event_name='purchase') as purchased
    from ga4.events where uid is not null and sid is not null
    group by uid,sid
), carts as (
    select uid,sid, min(ts) as cart from ga4.events join base using(uid,sid)
    where event_name='add_to_cart' and ts>viewed group by uid,sid
), checkouts as (
    select uid,sid, min(ts) as checkout from ga4.events join carts using(uid,sid)
    where event_name='begin_checkout' and ts>cart group by uid,sid
), paid as (
    select uid,sid, min(ts) as paid_at from ga4.events join checkouts using(uid,sid)
    where event_name='purchase' and ts>checkout group by uid,sid
), orders as (
    select uid,sid,count(*) as orders,sum(revenue) as revenue from ga4.orders group by uid,sid
)
select base.*, cart, checkout, paid_at,
       1 + (viewed is not null)::int + (cart is not null)::int
         + (checkout is not null)::int + (paid_at is not null)::int as stage,
       coalesce(orders,0) as orders, coalesce(revenue,0) as revenue,
       case when row_number() over(partition by uid order by started,sid)=1
            then 'First observed' else 'Returning' end as audience
from base left join carts using(uid,sid) left join checkouts using(uid,sid)
left join paid using(uid,sid) left join orders using(uid,sid);
