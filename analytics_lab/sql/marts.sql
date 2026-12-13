-- A published session-grain alternative to the event export. No event reconstruction.
create table ga4.sessions as
select user_fp as uid, row_number() over () as sid, session_date::date as day,
       device_category as device, channel_group as medium,
       case when user_type = 'New' then 'Session number 1' else user_type end as audience,
       page_views as views, max_step_reached as stage, has_purchase as purchased,
       orders, revenue_usd as revenue
from ga4.raw;

create table ga4.products as
select item_key as product, item_name as name, view_sessions as views,
       add_to_cart_sessions as adds, quantity_purchased as units, item_revenue_usd as revenue
from ga4.raw_products;
