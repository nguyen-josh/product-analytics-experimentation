-- GoogleSQL. Keep one row per event. Session and items must not cross-multiply.
SELECT event_date, event_timestamp, event_name, user_pseudo_id,
  (SELECT ANY_VALUE(value.int_value) FROM UNNEST(event_params)
   WHERE key = 'ga_session_id') AS ga_session_id,
  device.category AS device, traffic_source.medium AS medium,
  ecommerce.transaction_id AS transaction_id,
  ecommerce.purchase_revenue_in_usd AS revenue_usd,
  TO_JSON_STRING(ARRAY(
    SELECT AS STRUCT item_id, item_name, quantity, item_revenue_in_usd
    FROM UNNEST(items)
  )) AS items_json
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
