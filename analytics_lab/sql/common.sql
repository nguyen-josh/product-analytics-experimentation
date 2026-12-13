create table ga4.users as
select uid, min(day) as first_observed, max(day) as last_observed,
       count(*) as sessions, sum(orders) as orders, sum(revenue) as revenue
from ga4.sessions group by uid;

create table ga4.daily as
select day, count(distinct uid) as users, count(*) as sessions, sum(views) as views,
       count(distinct uid) filter(where purchased) as buyers, sum(orders) as orders,
       sum(revenue) as revenue
from ga4.sessions group by day;
