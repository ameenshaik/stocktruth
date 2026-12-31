# Olist data profile

Generated 2026-12-31 00:20 UTC by `profile_olist.py`. Used to calibrate the StockTruth simulators.

## Coverage

Date range and total orders; sets the replay window and the time-compression factor.

| first_order | last_order | orders | customers |
| --- | --- | --- | --- |
| 2016-09-04 21:15:19 | 2018-10-17 17:30:18 | 99,441 | 99,441 |

## Monthly order volume

Seasonality and ramp-up; choose a stable window to replay.

| month | orders |
| --- | --- |
| 2016-09 | 4 |
| 2016-10 | 324 |
| 2016-12 | 1 |
| 2017-01 | 800 |
| 2017-02 | 1,780 |
| 2017-03 | 2,682 |
| 2017-04 | 2,404 |
| 2017-05 | 3,700 |
| 2017-06 | 3,245 |
| 2017-07 | 4,026 |
| 2017-08 | 4,331 |
| 2017-09 | 4,285 |
| 2017-10 | 4,631 |
| 2017-11 | 7,544 |
| 2017-12 | 5,673 |
| 2018-01 | 7,269 |
| 2018-02 | 6,728 |
| 2018-03 | 7,211 |
| 2018-04 | 6,939 |
| 2018-05 | 6,873 |
| 2018-06 | 6,167 |
| 2018-07 | 6,292 |
| 2018-08 | 6,512 |
| 2018-09 | 16 |
| 2018-10 | 4 |

## Order status mix

Cancellation and unavailability rates feed the OrderCancelled rules.

| order_status | orders | pct |
| --- | --- | --- |
| delivered | 96,478 | 97.02 |
| shipped | 1,107 | 1.11 |
| canceled | 625 | 0.63 |
| unavailable | 609 | 0.61 |
| invoiced | 314 | 0.32 |
| processing | 301 | 0.30 |
| created | 5 | 0.01 |
| approved | 2 | 0.00 |

## When cancellations happen

Whether cancels come before approval or after carrier handoff shapes the early-cancel logic.

| canceled | approved_before_cancel | reached_carrier | delivered_anyway |
| --- | --- | --- | --- |
| 625 | 484 | 75 | 6 |

## Lifecycle timing, delivered orders (hours)

Approval delay and pick-to-carrier time calibrate allocation backlog and shipment lag.

| step | p50 | p90 | p99 |
| --- | --- | --- | --- |
| purchase_to_approval | 0.30 | 34.60 | 89.80 |
| approval_to_carrier | 43.60 | 143.80 | 409.20 |

## Units per order

Olist has one row per unit; basket size drives hold and allocation quantities.

| units | orders | pct |
| --- | --- | --- |
| 1 | 88,863 | 90.06 |
| 2 | 7,516 | 7.62 |
| 3 | 1,322 | 1.34 |
| 4 | 505 | 0.51 |
| 5 | 204 | 0.21 |
| 6+ | 256 | 0.26 |

## Multi-product and multi-seller orders

Multi-seller orders become multi-DC orders: one order, several ledger keys.

| orders_with_items | pct_multi_product | pct_multi_seller |
| --- | --- | --- |
| 98,666 | 3.28 | 1.30 |

## Product concentration

How much volume the top products carry; validates a 2000-SKU catalog.

| products | sold_once | top_100_pct | top_500_pct | top_1000_pct | top_2000_pct |
| --- | --- | --- | --- | --- | --- |
| 32,951 | 18,117 | 12.70 | 26.40 | 34.80 | 45.20 |

## ABC classes within the top 2000 products

A = first 80% of units, B = next 15%, C = last 5%; drives buffers and count frequency.

| class | skus | units | min_units | max_units |
| --- | --- | --- | --- | --- |
| A | 1,100 | 40,721 | 14 | 527 |
| B | 637 | 7,645 | 10 | 14 |
| C | 263 | 2,549 | 9 | 10 |

## Category mix of the top 2000 products

Maps Olist categories to Meridian's (home, electronics accessories, beauty, sports and toys, garden).

| category | skus | units | pct_units |
| --- | --- | --- | --- |
| health_beauty | 178 | 5,223 | 10.30 |
| bed_bath_table | 205 | 5,186 | 10.20 |
| computers_accessories | 156 | 4,598 | 9.00 |
| watches_gifts | 103 | 3,580 | 7.00 |
| furniture_decor | 133 | 3,398 | 6.70 |
| sports_leisure | 161 | 3,166 | 6.20 |
| garden_tools | 35 | 2,951 | 5.80 |
| housewares | 131 | 2,500 | 4.90 |
| telephony | 109 | 2,290 | 4.50 |
| cool_stuff | 79 | 2,238 | 4.40 |
| electronics | 76 | 1,725 | 3.40 |
| perfumery | 66 | 1,711 | 3.40 |
| toys | 68 | 1,564 | 3.10 |
| baby | 63 | 1,272 | 2.50 |
| auto | 49 | 1,183 | 2.30 |
| office_furniture | 45 | 1,075 | 2.10 |
| stationery | 39 | 845 | 1.70 |
| fashion_bags_accessories | 27 | 631 | 1.20 |
| pet_shop | 34 | 585 | 1.10 |
| unknown | 21 | 575 | 1.10 |

## Units by seller state

Seller geography becomes the 5 DCs; group states so DC sizes come out uneven, as designed.

| seller_state | units | pct_units |
| --- | --- | --- |
| SP | 80,342 | 71.30 |
| MG | 8,827 | 7.80 |
| PR | 8,671 | 7.70 |
| RJ | 4,818 | 4.30 |
| SC | 4,075 | 3.60 |
| RS | 2,199 | 2.00 |
| DF | 899 | 0.80 |
| BA | 643 | 0.60 |
| GO | 520 | 0.50 |
| PE | 448 | 0.40 |
| MA | 405 | 0.40 |
| ES | 372 | 0.30 |
| MT | 145 | 0.10 |
| CE | 94 | 0.10 |
| RN | 56 | 0.00 |
| MS | 50 | 0.00 |
| PB | 38 | 0.00 |
| RO | 14 | 0.00 |
| PI | 12 | 0.00 |
| SE | 10 | 0.00 |
| PA | 8 | 0.00 |
| AM | 3 | 0.00 |
| AC | 1 | 0.00 |

## Orders by customer state (top 10)

Customer regions for the order replayer.

| customer_state | orders | pct |
| --- | --- | --- |
| SP | 41,746 | 42.00 |
| RJ | 12,852 | 12.90 |
| MG | 11,635 | 11.70 |
| RS | 5,466 | 5.50 |
| PR | 5,045 | 5.10 |
| SC | 3,637 | 3.70 |
| BA | 3,380 | 3.40 |
| DF | 2,140 | 2.20 |
| ES | 2,033 | 2.00 |
| GO | 2,020 | 2.00 |

## Orders by hour of day

Intraday rhythm for the replayer.

| hour | orders | pct |
| --- | --- | --- |
| 0 | 2,394 | 2.40 |
| 1 | 1,170 | 1.20 |
| 2 | 510 | 0.50 |
| 3 | 272 | 0.30 |
| 4 | 206 | 0.20 |
| 5 | 188 | 0.20 |
| 6 | 502 | 0.50 |
| 7 | 1,231 | 1.20 |
| 8 | 2,967 | 3.00 |
| 9 | 4,785 | 4.80 |
| 10 | 6,177 | 6.20 |
| 11 | 6,578 | 6.60 |
| 12 | 5,995 | 6.00 |
| 13 | 6,518 | 6.60 |
| 14 | 6,569 | 6.60 |
| 15 | 6,454 | 6.50 |
| 16 | 6,675 | 6.70 |
| 17 | 6,150 | 6.20 |
| 18 | 5,769 | 5.80 |
| 19 | 5,982 | 6.00 |
| 20 | 6,193 | 6.20 |
| 21 | 6,217 | 6.30 |
| 22 | 5,816 | 5.80 |
| 23 | 4,123 | 4.10 |

## Orders by day of week

Weekly rhythm for the replayer (0 = Sunday).

| dow | orders | pct |
| --- | --- | --- |
| 0 | 11,960 | 12.00 |
| 1 | 16,196 | 16.30 |
| 2 | 15,963 | 16.10 |
| 3 | 15,552 | 15.60 |
| 4 | 14,761 | 14.80 |
| 5 | 14,122 | 14.20 |
| 6 | 10,887 | 10.90 |

## Peak days

Real spike sizes (Black Friday 2017 expected) calibrate the flash-sale scenario S8.

| day | orders | times_median |
| --- | --- | --- |
| 2017-11-24 | 1,176 | 7.90 |
| 2017-11-25 | 499 | 3.40 |
| 2017-11-27 | 403 | 2.70 |
| 2017-11-26 | 391 | 2.60 |
| 2017-11-28 | 380 | 2.60 |
| 2018-05-07 | 372 | 2.50 |
| 2018-08-06 | 372 | 2.50 |
| 2018-08-07 | 370 | 2.50 |
| 2018-05-14 | 364 | 2.50 |
| 2018-05-16 | 357 | 2.40 |

## Data quality issues

Real messiness worth reproducing in the simulators, or guarding against.

| issue | rows_affected |
| --- | --- |
| duplicate order_id | 0 |
| unparseable purchase timestamp | 0 |
| approved before purchased | 0 |
| handed to carrier before approval | 1,359 |
| delivered before handed to carrier | 23 |
| delivered order missing delivery date | 8 |
| order items with no matching order | 0 |
| products with no category | 610 |
| orders with no items | 775 |
