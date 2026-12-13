-- Do not deduplicate by purchase history. The release has no customer key.
create table hillstrom.customers as
select row_number() over () as uid, trim(segment) as arm,
       recency::integer as recency, history_segment, history::double as history,
       mens::integer as mens, womens::integer as womens, zip_code,
       newbie::integer as newbie, channel,
       visit::integer as visit, conversion::integer as conversion,
       spend::double as revenue
from hillstrom.raw;
