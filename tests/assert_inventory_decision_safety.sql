-- Unknown balances and negative signals cannot become purchase suggestions.
select store, product_id
from {{ ref('mart_inventory_risk') }}
where
  (risk_status in ('Unknown inventory','Review data') and (target_stock is not null or reorder_qty is not null))
  or (risk_status not in ('Unknown inventory','Review data') and
      (on_hand is null or on_hand < 0 or avg_daily_28 < 0 or
       target_stock is distinct from ceil(avg_daily_28 * 14) or
       reorder_qty is distinct from greatest(target_stock - on_hand, 0)))
  or (inventory_evidence in ('missing','legacy_zero_unverified') and
      (risk_status <> 'Unknown inventory' or on_hand is not null))
  or (risk_status = 'Out of stock' and inventory_observed is not true)
