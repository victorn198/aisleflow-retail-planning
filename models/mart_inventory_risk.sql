select
  store, product_id, avg_daily_28,
  reported_on_hand, on_hand, stock_as_of, inventory_evidence, inventory_observed,
  target_stock, reorder_qty, risk_status
from {{ source('raw', 'demand_signal') }}
