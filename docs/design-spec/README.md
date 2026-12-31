# StockTruth design specification

Dec 29, 2026 · @Ameen Shaik

## Summary

StockTruth keeps an accurate, explainable, near-real-time view of sellable inventory per SKU per distribution center, serves it to checkout, and continuously proves it against physical cycle counts. It is a portfolio-grade streaming data platform built for a fictional US online retailer, Meridian Goods.

This document has two parts. Sections 1 to 6 are the functional specification: the business problem, rules, requirements, scope and event catalog, all agreed. Sections 7 to 11 are the technical design: the end-to-end data flow and the lifecycle of the data and the platform.

| Item | Decision |
| --- | --- |
| Business persona | Omnichannel online retailer, 5 US distribution centers |
| Core output | Available-to-promise (ATP) per SKU per DC, with an audit trail and reconciliation |
| Release plan | V1 correct availability, V2 explain every discrepancy, V3 stress, experiment and AWS |
| Stream processing | Flink SQL plus one small Java component for lifecycle and hold expiry |
| Effort | About 10 weeks at 8 to 10 hours per week |
| Cost | $0 locally; about $5 to $10 total for the AWS phase |

## 1. Problem and business context

A retailer selling online from several distribution centers must answer one question thousands of times a minute: can I promise this item to this customer, from this location, right now? When inventory numbers are stale, wrong or unexplainable, four things happen:

- **Oversells:** the site shows in stock, the order is accepted, then cancelled.
- **Phantom out-of-stocks:** the site shows out of stock while sellable units sit on a shelf.
- **Record drift:** the system count diverges from the physical count, and nobody knows why.
- **Defensive buffers:** planners hold back extra stock because the numbers cannot be trusted.

IHL Group’s 2026 study puts inventory distortion (out-of-stocks plus overstocks) at about $1.7 trillion a year worldwide, with out-of-stocks almost two-thirds of it ([IHL Group](https://www.ihlservices.com/product/inventory-distortion/)).

### Meridian Goods

A fictional mid-size US online retailer of general merchandise. It sells online only and ships from five regional DCs.

| DC | Region served | Size |
| --- | --- | --- |
| Reno, NV | West | Large |
| Dallas, TX | South Central | Large |
| Columbus, OH | Midwest | Medium |
| Atlanta, GA | Southeast | Medium |
| Lehigh Valley, PA | Northeast | Largest |

| Category | Behavior that stresses the system |
| --- | --- |
| Electronics accessories | Higher value, theft-prone, strict count tolerance |
| Home and bed/bath | High volume, steady demand |
| Beauty | Fast movers, frequent small orders |
| Sports, toys | Seasonal spikes around holidays |
| Garden | Strongly seasonal (spring) |

SKUs are classified by cumulative unit volume: A covers the first 80% of units (1,100 SKUs), B the next 15% (637), C the last 5% (263). A sixth category, Other (auto, stationery, pets and small categories), holds about 16.5% of units.

Order patterns come from the public Olist e-commerce dataset. A bootstrapped generator samples real Olist orders as templates (basket, products, category) and times them with Olist’s hourly, weekly and Black Friday curves, at Meridian’s own rate. Holds, warehouse activity, counts and returns are simulated from the rules in section 3.

## 2. Actors, processes and glossary

### Actors

| Actor | Needs from StockTruth |
| --- | --- |
| Customer (indirect) | An accurate in-stock or ships-in-N-days promise |
| Checkout / order management | ATP per SKU per DC, fast enough to accept or reject an order |
| Inventory planners | Stockout risk by SKU and DC; how much buffer to hold |
| DC operations | Count variances with likely causes, to investigate the right locations |
| Finance / inventory control | Shrinkage, record accuracy, an audit trail for every change |
| Customer service | Why a specific order was cancelled for lack of stock |
| Data platform team | Freshness, completeness and correctness guarantees; replay of history |

### Business processes

1. **Receive:** supplier units arrive against a purchase order and become sellable on hand.
2. **Hold:** checkout starts and units are held for 15 minutes; an unconverted hold expires.
3. **Allocate:** the order is placed and units are committed to it.
4. **Release:** payment fails or the customer cancels before shipment.
5. **Ship:** the DC picks, packs and ships; on hand falls and the allocation is consumed.
6. **Return:** the item comes back, is inspected, then restocked or scrapped.
7. **Adjust:** DC staff record damage, theft or found units.
8. **Cycle count:** staff count a rotating subset of locations daily; the system compares.

Transfers between DCs are a stretch goal, out of the first versions.

### Glossary

| Term | Meaning |
| --- | --- |
| On hand | Units physically in the DC, sellable or not |
| Unsellable | On hand but blocked: damaged, awaiting inspection, quarantined |
| Allocated | Committed to placed orders, not yet shipped |
| Held | Temporarily held by active checkouts; expires automatically |
| Safety buffer | Units withheld from promising, to absorb error and staleness |
| ATP | On hand − unsellable − allocated − held − safety buffer, shown floored at zero |
| Inventory record accuracy (IRA) | Share of counted locations where system quantity matches physical within tolerance |
| Oversell | An order accepted when true ATP was zero |
| Phantom out-of-stock | ATP shown as zero while sellable units existed |

**Inventory ledger:** the append-only record of every quantity change, one entry per change per SKU, DC and bucket; balances are derived by summing it. It counts units, not money, and is not the finance General Ledger. Its closest ERP equivalent is a material transactions table such as Oracle EBS MTL\_MATERIAL\_TRANSACTIONS.

## 3. Business rules and scale

All rules below are configuration, not code, so scenarios can change them without a release.

| Rule | Default |
| --- | --- |
| When holds are placed | At checkout start, not add-to-cart |
| Hold length | 15 minutes, no extension |
| Checkout abandonment | About 25% of holds expire |
| Allocation | At order placement |
| Payment failure after placement | About 1% of orders |
| Customer cancellation before shipment | 0.6% of orders; 77% after payment approval, 12% after carrier pickup (anomalies) |
| Oversell policy | Order flagged oversold; customer service cancels or delays |
| DC per order line | Nearest DC to the customer’s region; one DC per order; other sourcing is out of scope |
| Safety buffer | A: max(2 units, 10% of average daily demand); B: 1 unit; C: none |
| Displayed availability | In stock if ATP > 0 after buffer; low stock if 1 to 5 |
| Pick and ship lead time | Long-tailed: p50 12 h, p90 30 h, p99 72 h after order |
| Returns | About 8% of shipped units, 5 to 30 days later; inspection 1 to 3 days; 85% restocked |
| Shrinkage | Configurable loss rate, higher for electronics |
| Cycle count frequency | A monthly, B quarterly, C twice a year (rotating daily) |
| Variance tolerance | Auto-adjust within ±1 unit or 2%; electronics: every variance investigated |
| Traceability | Every quantity change traces to a source event |

### Scale

The business numbers and the simulated numbers are the same. Volume is a generator setting, about 200 times Olist’s real volume.

| Dimension | Value |
| --- | --- |
| Active SKUs | \~2,000 |
| Inventory positions (SKU × DC) | \~10,000 |
| Normal order rate | \~30 orders/min daily average (\~43,000/day); 1.5 to 48 per minute by hour of day |
| Peak (flash sale) | Peak day 8× normal (Black Friday shape); flash-sale burst 20× for 15 minutes |
| Events per order | \~5 to 7 |
| Peak event rate | A few hundred events per second |
| Audit history | 13 months |

### Calibration from data profiling

Profiling the Olist data (docs/data-profile.md, 31 December 2026) set these simulator values.

| Setting | Value | Evidence |
| --- | --- | --- |
| Template window | June 2017 to August 2018, about 87,700 orders | Earlier months are ramp-up; September 2018 onward is a cut-off artifact |
| Catalog | Top 2,000 products (45% of Olist units); only orders fully in the catalog are templates | 18,117 products sold once |
| DC by customer region | Lehigh Valley \~42% (SP); Reno \~19% (RJ, SC, ES); Dallas \~17% (MG, GO, DF, MT, MS); Atlanta \~11% (BA, north and northeast); Columbus \~11% (RS, PR) | Seller states are 71% SP, so sellers cannot define DCs |
| Basket | 90% single unit; 3.3% multi-product | Units per order |
| Categories | Home 23.9%, Electronics accessories 23.9%, Sports and toys 16.2%, Beauty 13.7%, Garden 5.8%, Other 16.5% | Category mix of the catalog |
| Rhythm | Hour-of-day and day-of-week curves from Olist; Monday and Tuesday highest | Hourly and weekly profiles |
| Clock skew | \~1.4% of WMS events time-shifted against the OMS | 1,359 orders handed to carrier before approval |
| Contract violations | Orders without lines (\~0.8%) go to the dead-letter queue | 775 orders with no items |
| Oversell baseline | 0.61% of orders | Olist status unavailable |

## 4. Requirements

### Functional

| ID | Area | Requirement |
| --- | --- | --- |
| FR1 | Availability | Maintain ATP per SKU per DC, updated as events occur |
| FR2 | Availability | Answer ATP for a SKU at a DC, and which DCs can fulfil a SKU |
| FR3 | Availability | Place, convert and expire checkout holds per the rules |
| FR4 | Availability | Apply safety buffers by SKU class from configuration |
| FR5 | Audit | Reconstruct ATP for any SKU, DC and time, with the events behind it |
| FR6 | Audit | For a cancelled order, determine whether it was oversold and why |
| FR7 | Reconciliation | At every cycle count, compare physical quantity with on hand as of the count time |
| FR8 | Reconciliation | Classify each variance: shrinkage, missed or duplicated event, ordering, count error, unknown |
| FR9 | Reconciliation | Report IRA by DC, SKU class and week |
| FR10 | Monitoring | Alert on stale availability, variance over threshold, oversell spikes |
| FR11 | Reporting | Daily KPIs: oversell, phantom out-of-stock, IRA, shrinkage, abandonment, freshness |

### Non-functional

| Requirement | Target | Why |
| --- | --- | --- |
| Freshness | 95% of events reflected in ATP within 5 seconds | Stale ATP causes oversells during spikes |
| Correctness | No event counted twice or lost, including during failures | A double-counted shipment corrupts stock silently |
| Query availability | Lookups keep working when analytics are down | Checkout never waits on reporting |
| Auditability | Any number explainable from source events for 13 months | Finance audits, customer disputes |
| Recoverability | All inventory state rebuildable from history | Recovery from bugs, backfills after logic changes |
| Privacy | No customer personal data; orders keyed by ID and region only | Minimal compliance scope |

## 5. Scenarios, scope and acceptance

### Scenarios

| ID | Scenario | Expected behavior | Release |
| --- | --- | --- | --- |
| S1 | Two customers try to buy the last unit at once | One succeeds; any slip-through is recorded as an oversell with cause race | V2 |
| S2 | A cancellation arrives before its order | No negative allocation; applied once the order appears | V1 |
| S3 | Payment fails after allocation | Units released exactly once | V1 |
| S4 | The warehouse sends the same shipment twice | On hand decreases once | V1 |
| S5 | Warehouse down for 30 minutes, then a burst | ATP flagged stale, then catches up correctly; alert fires | V2 |
| S6 | Cycle count while picks are in progress | Compared as of count time; in-flight picks create no false variance | V1 |
| S7 | A shipment with no matching order | Processed and flagged as unmatched consumption | V2 |
| S8 | Flash sale at 20× normal rate | Freshness degrades gracefully; oversell rate measured | V3 |
| S9 | Return restocked at a different DC | That DC gains stock after inspection | V2 |
| S10 | Logic bug found in last month’s processing | History reprocessed; corrected numbers produced with a record of changes | V3 |

### Releases

| Release | Theme | Weeks |
| --- | --- | --- |
| V1 | Correct availability, proven against physical counts (receive, hold, allocate, release, ship, basic count comparison) | 1 to 7 |
| V2 | Explain every discrepancy (returns, adjustments, variance root causes, alerts) | 8 to 9 |
| V3 | Operate under stress and show business value (flash sale, reprocessing, freshness-vs-buffer experiment, AWS) | 10 and later |

If time runs short, the AWS phase is cut before the experiment.

### V1 acceptance criteria

1. **AC1 Receipt:** given 0 on hand, when 50 units are received, then on hand is 50 and ATP is 50 minus the buffer.
2. **AC2 Hold and expiry:** given ATP 10, a 2-unit hold makes ATP 8; with no order in 15 minutes, ATP returns to 10.
3. **AC3 Conversion:** an order within 15 minutes moves 2 units from held to allocated; ATP is unchanged.
4. **AC4 Payment failure (S3):** allocated falls by exactly 2, even if the failure event arrives twice.
5. **AC5 Early cancellation (S2):** the order is treated as cancelled when it arrives; nothing is allocated. If it never arrives within the cutoff, an anomaly is recorded.
6. **AC6 Duplicate shipment (S4):** on hand falls by 2 once; the allocation is consumed once.
7. **AC7 Count timing (S6):** on hand 40 at a 10:00 count, 3 units shipped at 10:02, count result 40 recorded for 10:00: variance is 0.
8. **AC8 Explainability:** for any SKU, DC and time, the listed ledger entries sum to the displayed ATP.
9. **AC9 Crash safety:** after the processing job is killed and restarted, the ledger has no duplicates and no gaps versus the sources.

### KPIs

V1: ATP freshness (median and p95), basic IRA, hold conversion and abandonment, ledger completeness. V2 adds oversell rate (baseline to beat: Olist’s real 0.61% of orders marked unavailable) and variance root-cause breakdown. V3 adds the experiment: how much smaller safety buffers can be at the same oversell rate when data is fresher.

## 6. Event catalog

Two source systems emit business events; StockTruth derives hold expiry, the inventory ledger and anomalies. The order system does not send a hold-expired event: StockTruth decides expiry from the 15-minute rule.

| Source | How events arrive | Owns |
| --- | --- | --- |
| Order management (OMS) | Transactional outbox, captured by CDC | Holds, orders, payments, cancellations |
| Warehouse management (WMS) | CDC on its tables | Receipts, shipments, returns, inspections, adjustments, counts |
| StockTruth | Its own outputs | Hold expiry, ledger, anomalies |

### Events

| Event | Source | Meaning | Key fields | Release |
| --- | --- | --- | --- | --- |
| HoldPlaced | OMS | Checkout started; units held | hold\_id, sku, dc, quantity, placed\_at | V1 |
| HoldCancelled | OMS | Shopper explicitly left checkout | hold\_id, cancelled\_at | V1 |
| OrderPlaced | OMS | Checkout completed | order\_id, lines (sku, dc, quantity, hold\_id), customer\_region, placed\_at | V1 |
| PaymentFailed | OMS | Payment declined after placement | order\_id, failed\_at | V1 |
| OrderCancelled | OMS | Customer or fraud cancellation before shipment | order\_id, reason, cancelled\_at | V1 |
| ReceiptRecorded | WMS | Supplier units received and put away | receipt\_id, po\_id, sku, dc, quantity, received\_at | V1 |
| ShipmentConfirmed | WMS | Units left the building | shipment\_id, order\_id (may be empty), lines, dc, shipped\_at | V1 |
| CycleCountRecorded | WMS | Physical count of a location | count\_id, sku, dc, counted\_quantity, counted\_at, recorded\_at | V1 |
| ReturnReceived | WMS | Returned item awaiting inspection | return\_id, order\_id, sku, dc, quantity, received\_at | V2 |
| ReturnInspected | WMS | Inspection result (row update) | return\_id, result, inspected\_at | V2 |
| AdjustmentRecorded | WMS | Damage, theft, found units, correction | adjustment\_id, sku, dc, quantity change, reason, adjusted\_at | V2 |

### Ledger effects

Each source event becomes one or more ledger entries; each entry moves specific buckets.

| Ledger entry | Caused by | On hand | Unsellable | Allocated | Held |
| --- | --- | --- | --- | --- | --- |
| RECEIVE | ReceiptRecorded | +q |  |  |  |
| HOLD | HoldPlaced |  |  |  | +q |
| HOLD\_RELEASE | Expiry, HoldCancelled, or conversion |  |  |  | −q |
| ALLOCATE | OrderPlaced |  |  | +q |  |
| RELEASE | PaymentFailed, OrderCancelled |  |  | −q |  |
| CONSUME | ShipmentConfirmed, matched order | −q |  | −q |  |
| UNMATCHED\_SHIP | ShipmentConfirmed, no order | −q |  |  |  |
| RETURN\_PENDING | ReturnReceived | +q | +q |  |  |
| RETURN\_RESTOCK | ReturnInspected, pass |  | −q |  |  |
| RETURN\_SCRAP | ReturnInspected, fail | −q | −q |  |  |
| ADJUST | AdjustmentRecorded | ±q |  |  |  |
| COUNT\_ADJUST | CycleCountRecorded, within tolerance | ±q |  |  |  |

A conversion releases the hold and allocates in the same step, so ATP does not change. A variance above tolerance creates no ledger entry; it goes to investigation.

### Identity and time rules

1. Every event has a unique ID: the outbox row ID, or for WMS changes the table key plus the change’s log position. It is the deduplication key.
2. Every event carries when it happened, separate from when it was recorded; business logic uses the occurred time.
3. Cycle counts carry counted\_at, the moment of counting, not when the result was entered.
4. Ordering is guaranteed only within one source for one key; nothing orders OMS events against WMS events.
5. No customer personal data: orders carry customer region only.

### Anomalies (recorded, never applied)

- A cancellation that never finds its order within the cutoff.
- A cancellation after shipment.
- A shipment for an unknown order after the cutoff (S7).
- A hard delete from the WMS.
- On hand going negative at any DC.

### Planned messiness

| Messiness | Applied to |
| --- | --- |
| Exact duplicates | All events |
| Late arrival, minutes to hours | Shipments, returns, count results |
| Cancellation before order | OrderCancelled |
| Burst after an outage | All WMS events (V2, S5) |
| Shipment with no order | ShipmentConfirmed (V2, S7) |
| Unrecorded shrinkage | Physical stock only; revealed by counts |

## 7. Data flow architecture

All inventory changes become entries in one ledger, and every output (ATP, history, KPIs) is derived from that ledger.

![Diagram: Every inventory number flows through one ledger, from source tables to ATP (StockTruth data flow · 6 layers, source tables to ATP and gold KPIs)](images/chart-f16e1064d17db516.png)

+ StockTruth end-to-end data flow; arrows show the direction data moves
+ 1 · Source systems (Postgres)
  + Order replayer · Olist patterns, holds
  + orders\_db (OMS) · tables + outbox
  + WMS simulator · receipts and counts
  + wms\_db (WMS) · WMS tables
+ 2 · Capture (Kafka Connect)
  + Outbox CDC · Debezium event router
  + Schema Registry · Avro, backward compat
  + Table CDC · Debezium, per table
+ 3 · Kafka 4.3 topics (Avro)
  + Ledger topics (highlighted) · oms, wms, recon
  + OMS topics · holds, orders
  + Output topics · ATP and variances
  + WMS topics · shipments and counts
+ 4 · Flink 2.3 jobs
  + Job B2 · SQL · ledger sum to ATP
  + Job A · Java · holds, orders, timers
  + Job C · SQL · counts vs on hand
  + Job B1 · SQL · WMS events to ledger
+ 5 · Serving and lakehouse
  + atp\_current · Postgres, upserts
  + ATP API · read by checkout
  + Iceberg silver · ledger and variances
  + Iceberg bronze · raw events, Connect
+ 6 · Analytics and operations
  + Airflow 3 · dbt, upkeep, backfill
  + Monitoring · alerts on freshness
  + dbt on Trino · gold KPIs and marts
  + Spark · compaction, rebuilds
+ Order replayer → orders\_db (OMS)
+ WMS simulator → wms\_db (WMS)
+ orders\_db (OMS) → Outbox CDC
+ wms\_db (WMS) → Table CDC
+ Outbox CDC → OMS topics
+ Table CDC → WMS topics
+ Ledger topics → Job B2 · SQL
+ OMS topics → Job A · Java
+ WMS topics → Job B1 · SQL
+ Job C · SQL → Output topics
+ Job B2 · SQL → atp\_current
+ Job C · SQL → Iceberg silver
+ atp\_current → ATP API
+ ATP API → Order replayer
+ WMS topics → Iceberg bronze
+ Iceberg silver → dbt on Trino
+ Iceberg bronze → Spark

Jobs A, B1 and C append to the ledger topics; Job B2 sums the ledger into ATP, writing atp\_current and the ATP topic. Job C also reads cycle counts from the WMS topics. The left loop is the replayer checking ATP before each order; the right path is the Connect sink landing raw topics in bronze.

## 8. Data flow, stage by stage

Data moves through six stages; each has one owner, one guarantee and one place where it can fail.

### Stage 1: source systems

- **Order replayer** (Python) turns Olist orders into Meridian checkouts. Before each order it calls the ATP API, so oversells caused by stale data are measurable.
- **orders\_db** holds OMS tables (holds, orders, order\_lines, payments) plus an **outbox** table. Each business change and its event row are written in one transaction, so no event is lost or invented.
- **WMS simulator** (Python) writes receipts, shipments, cycle counts and, in V2, returns and adjustments into **wms\_db**. It applies shrinkage, late count entry and the other planned messiness.

### Stage 2: capture

- **Debezium outbox connector** reads only the outbox table and routes each event to a topic per aggregate (holds, orders).
- **Debezium table connector** streams every WMS table change.
- Both use Postgres logical replication slots with heartbeats, and publish **Avro** records registered in **Schema Registry** with backward compatibility enforced.
- Debezium delivers at least once: a connector restart can resend events. Deduplication downstream is therefore required, not optional.

### Stage 3: Kafka topics

| Topic | Key | Written by | Read by | Cleanup |
| --- | --- | --- | --- | --- |
| oms.holds | hold\_id | Outbox connector | Job A, bronze sink | Delete, 7 days |
| oms.orders | order\_id | Outbox connector | Job A, bronze sink | Delete, 7 days |
| wms.receipts, wms.shipments, wms.cycle\_counts, wms.returns, wms.adjustments | Table key | Table connector | Jobs A, B1, C; bronze sink | Delete, 7 days |
| ledger.oms | sku + dc | Job A | Job B2, silver sink | Delete, 7 days |
| ledger.wms | sku + dc | Job B1 | Job B2, silver sink | Delete, 7 days |
| ledger.recon | sku + dc | Job C | Job B2, silver sink | Delete, 7 days |
| atp.changelog | sku + dc | Job B2 | Job C, serving check | Compacted |
| recon.variances | count\_id | Job C | Silver sink, alerts | Delete, 7 days |
| anomalies | source event\_id | Jobs A, B1 | Silver sink, alerts | Delete, 7 days |
| \*.dlq | source event\_id | All jobs | Manual triage | Delete, 30 days |

Kafka holds a week of replayable history; the 13-month record lives in Iceberg.

### Stage 4: stream processing (Flink 2.3)

| Job | Language | Input | Logic | Output |
| --- | --- | --- | --- | --- |
| A: Lifecycle | Java DataStream | oms.holds, oms.orders, wms.shipments | Dedup by event ID; hold timers (15 min, event time); order state machine; early-cancel buffer with cutoff | ledger.oms (HOLD, HOLD\_RELEASE, ALLOCATE, RELEASE, CONSUME), anomalies |
| B1: WMS ledger | Flink SQL | wms.receipts, wms.returns, wms.adjustments, wms.shipments without order | Dedup; map each change to ledger entries | ledger.wms (RECEIVE, RETURN\_\*, ADJUST, UNMATCHED\_SHIP) |
| B2: Availability | Flink SQL | ledger.oms, ledger.wms, ledger.recon; buffer config | Sum bucket deltas by SKU and DC; apply buffer; compute ATP and its source timestamp | atp\_current (upsert), atp.changelog, Iceberg history |
| C: Reconciliation | Flink SQL | wms.cycle\_counts, atp.changelog | Event-time temporal join: on hand as of counted\_at; compare to tolerance | ledger.recon (COUNT\_ADJUST), recon.variances |

Job C writes COUNT\_ADJUST entries that Job B2 reads. The loop runs through Kafka, never inside one job, so each job keeps simple checkpoints.

### Stage 5: serving and lakehouse

- **atp\_current** (Postgres) holds one row per SKU and DC: the four buckets, buffer, ATP, the newest source timestamp and a version. Writes are upserts that apply only when the version is newer.
- **ATP API** (FastAPI) answers ATP for a SKU at a DC and across DCs, and reports freshness on its health endpoint.
- **Bronze** Iceberg tables: every raw topic, written by the Iceberg Kafka Connect sink, with topic, partition and offset kept for completeness checks.
- **Silver** Iceberg tables: the ledger, ATP history, variances and anomalies, written by Flink and committed on each checkpoint.
- **Gold** tables: built by dbt on Trino, such as daily position, inventory movement, count variance with root cause, hold funnel, oversell (V2) and daily KPIs.

### Stage 6: analytics and operations

- **Airflow 3** runs dbt builds, the source-to-ledger completeness check, Iceberg maintenance and backfills.
- **Spark** runs compaction and full rebuilds from bronze.
- **Prometheus, Grafana and Alertmanager** watch freshness, consumer lag, checkpoints, replication slot WAL, variances and anomalies.

### Delivery guarantee at each hop

| Hop | Guarantee | How |
| --- | --- | --- |
| Source table to outbox | Atomic | One database transaction |
| Postgres to Kafka (Debezium) | At least once | Offsets in Kafka; restarts resend |
| Kafka to Flink to Kafka | Exactly once | Checkpoints plus Kafka transactions; readers use read\_committed |
| Duplicates from Debezium | Removed | Dedup by source event ID in Jobs A and B1 |
| Flink to Postgres | Effectively once | Versioned upsert; replays are harmless |
| Flink to Iceberg | Exactly once | Iceberg commit on checkpoint |
| Kafka to bronze (Connect sink) | Exactly once per offset | Sink commits offsets with each Iceberg commit |

### Freshness measurement

Every ledger entry carries the source commit timestamp. atp\_current keeps the newest one per row, so freshness is the time from source commit to ATP update. Flink exports it as a histogram for the 5-second, 95th-percentile target.

## 9. Data lifecycle

Every record is kept as long as the audit requirement needs it and no longer: 13 months in Iceberg, a week in Kafka, live state only where serving needs it.

### Retention by store

| Store | Holds | Kept | Removed by |
| --- | --- | --- | --- |
| orders\_db, wms\_db | Operational rows, outbox | Outbox rows 1 day; business rows per source system | Simulator cleanup job |
| Postgres WAL | Changes not yet read by Debezium | Until the replication slot confirms | Debezium offsets; alert on retained WAL |
| Kafka source and ledger topics | Replayable recent events | 7 days | Time-based deletion |
| Kafka atp.changelog | Latest ATP per SKU and DC | Latest value per key | Log compaction |
| Flink state | Open holds, open orders, dedup IDs, positions | Holds and orders until closed; dedup IDs 7 days | State TTL and timers |
| atp\_current | Current position per SKU and DC | Current only | Upsert |
| Iceberg bronze and silver | Raw events, ledger, history | 13 months | Airflow retention job (row delete), then snapshot expiry |
| Iceberg gold | KPIs and marts | 13 months detail; monthly aggregates 3 years | Airflow retention job |
| Iceberg snapshots | Time travel | 7 days rolling, plus a tag at each month end for 13 months | Snapshot expiry |

### Table maintenance

Flink commits to Iceberg on every checkpoint, so each table gains small files all day. Airflow runs Spark maintenance nightly:

1. Compact small data files into larger ones, partition by partition.
2. Rewrite manifests so query planning stays fast.
3. Expire snapshots older than 7 days, keeping month-end tags.
4. Remove orphan files left by failed writes.

Query time and file counts are recorded before and after, to show the effect of compaction with numbers.

### Schema evolution

| Change | Handling |
| --- | --- |
| Source adds an optional column | Debezium registers a new Avro version; backward compatible; bronze adds the column; jobs ignore it until used |
| Source renames or drops a column | Breaking: blocked by Schema Registry compatibility; shipped as a new topic version with both read during migration |
| Ledger entry gains a field | Optional field with a default; Flink state and Iceberg tables evolve in place |
| Business rule changes (buffer, tolerance) | Configuration only; takes effect from a stated time; history is not rewritten |

CI checks every Avro schema change against the registry before merge.

### Late data

- Events within the watermark delay are processed in event-time order.
- Holds and orders tolerate arrival out of order by design (early-cancel buffer, cutoff timers).
- Cycle counts may be entered hours late. Job C keeps on-hand history in state for 48 hours, so a late count still compares against the right moment.
- Anything later than the allowed lateness goes to a late-events table and is corrected by the next daily dbt build.

### Replay and reprocessing (S10)

Kafka keeps 7 days, so the 13-month rebuild source is bronze Iceberg.

1. Fix the job and give it a new version.
2. Run it over bronze history first, then continue on live Kafka, using a Flink hybrid source.
3. Write to new versioned ledger and history tables, leaving current ones untouched.
4. Compare old and new tables with a diff report by SKU, DC and day.
5. Switch readers to the new tables and rebuild atp\_current from the new ledger.
6. Keep the old tables, tagged, until the next month-end close.

For code upgrades that do not need history rewritten, Flink stops with a savepoint, the new version starts from it, and no data is reprocessed.

### Privacy

No customer personal data enters the platform, so there are no right-to-delete flows. Retention expiry is the only deletion mechanism.

## 10. Platform lifecycle

The platform is built, tested and run the same way everywhere: everything is code in one Git repository, and nothing is configured by hand.

### Environments

| Environment | Purpose | Runs on | Cost |
| --- | --- | --- | --- |
| Local | Daily development, demos | Docker Compose profiles: stream (\~8 GB), batch (\~5 to 6 GB), obs (\~0.5 GB) on a 16 GB MacBook Air | $0 |
| CI | Every push and pull request | GitHub Actions on a public repository | $0 |
| Integration | Scenario and chaos suite | Testcontainers inside CI, or locally | $0 |
| AWS demo | Cloud deployment skills | Terraform: S3, Glue catalog, Athena, EC2 spot; created for a demo, then destroyed | About $5 to $10 total |

### Configuration

- One YAML file per environment holds topics, business rules, buffers, tolerances and endpoints.
- Secrets come from a local .env file, or AWS SSM Parameter Store in the cloud; never from Git.
- Debezium and sink connectors are JSON files deployed through the Connect REST API by a script.
- Flink SQL jobs are SQL files in the repository, submitted by script.

### CI/CD pipeline

1. Lint and format checks for Java, Python and SQL.
2. Unit tests: Flink operator test harness for Job A (AC2 to AC6), pytest for simulators and the API.
3. Schema check: every Avro change tested for backward compatibility.
4. Build: the Job A jar and Docker images for simulators, API and chaos relay.
5. Integration tests: start the stack, replay a fixed dataset, run scenarios S1 to S10 with chaos toggles, run the kill test (AC9).
6. dbt build and tests against the integration output.
7. Publish images to GitHub Container Registry on merge to main.
8. Deploy: local by Makefile target; AWS by Terraform plan and apply, then job submission.

### Deploying a change

| Change | Procedure |
| --- | --- |
| Job A code | Stop with savepoint, deploy the new jar, restore from the savepoint |
| Flink SQL job | Stop with savepoint; restore if the plan is compatible, otherwise replay as in section 9 |
| Connector config | Update via REST; expect some duplicates after restart |
| Avro schema | Register a compatible version first, then deploy producers |
| dbt model | Merge; Airflow runs it; backfill affected partitions when logic changes |
| Infrastructure | Terraform plan reviewed in the pull request, then apply |

### Service levels

| Indicator | Objective | Alert when |
| --- | --- | --- |
| ATP freshness | p95 under 5 seconds | p95 over 5 seconds for 5 minutes |
| Ledger completeness | Source events equal ledger entries, daily | Any difference |
| Correctness | Ledger sums equal atp\_current, every hour | Any difference |
| Pipeline health | Checkpoints succeed; lag stays bounded | Two failed checkpoints in a row; lag growing for 10 minutes |
| Source safety | Replication slot WAL stays small | Retained WAL over the set limit |
| Business signals | Variances and anomalies near baseline | Rate over threshold |

### Failure modes and recovery

| Failure | Impact | Detected by | Recovery |
| --- | --- | --- | --- |
| Debezium connector stops | ATP goes stale; WAL grows on the source | Connector status, freshness, WAL alerts | Restart; duplicates removed downstream |
| Kafka broker restart | Brief pause | Lag and freshness | Automatic; producers retry |
| Flink job crash | Pause until restart | Job status, checkpoint alerts | Automatic restart from the last checkpoint; no duplicates (AC9) |
| Bad event that fails parsing | One event skipped | DLQ topic count | Fix and replay from the DLQ |
| Postgres serving down | ATP lookups fail | API health | Restore; rebuild from atp.changelog |
| Logic bug found later | Wrong history | Recon or diff reports | Reprocess from bronze (section 9) |
| Object storage full or down | Iceberg commits fail; Flink checkpoints fail | Checkpoint alerts | Free space or restore; jobs resume from checkpoint |

Each failure has a written runbook in the repository: what you see, what to check, what to run.

## 11. Technology stack and decisions

Versions are pinned to what the tools are tested with together, not to the newest release. Exact patch versions for Airflow, dbt, Trino and Lakekeeper are pinned in week 1 the same way.

| Layer | Tool | Version |
| --- | --- | --- |
| Sources | PostgreSQL (orders\_db, wms\_db, serving) | Pinned in week 1 |
| Simulators, API, DAGs | Python, FastAPI | Python 3.12 |
| Change capture | Debezium on Kafka Connect | 3.7.x Final |
| Event backbone | Apache Kafka, KRaft mode | 4.3.x |
| Contracts | Avro, Schema Registry | Pinned in week 1 |
| Stream processing | Apache Flink: Java DataStream (Job A), Flink SQL (B1, B2, C) | 2.3.1 |
| JVM | JDK 17 or 21 LTS, patched build | Pinned in week 1 |
| Table format | Apache Iceberg, format v2 | 1.12.0 |
| Catalog | Lakekeeper (Iceberg REST) | Pinned in week 1 |
| Object storage | SeaweedFS locally; S3 in AWS | Pinned in week 1 |
| Batch | Apache Spark, local mode | 4.1 |
| Transformations | dbt Core with Trino adapter | Pinned in week 1 |
| Query | Trino; DuckDB for ad hoc and tests | Pinned in week 1 |
| Orchestration | Apache Airflow | 3.x |
| Monitoring | Prometheus, Grafana, Alertmanager | Pinned in week 1 |
| Lineage (V3) | OpenLineage, Marquez | Pinned in week 1 |
| Infrastructure | Terraform, AWS (S3, Glue, Athena, EC2 spot) | Pinned in week 1 |
| CI | GitHub Actions, Testcontainers, JUnit 5, pytest | Current |

### Decision log

| # | Decision | Reason | Rejected |
| --- | --- | --- | --- |
| 1 | Omnichannel retailer persona | Widest employer relevance; fits the order dataset | Parts distributor |
| 2 | Outbox pattern for OMS events | Business change and event in one transaction; no dual write | App writes straight to Kafka |
| 3 | StockTruth owns hold expiry | Expiry is a rule applied to events; makes timers explicit | OMS emits expiry events |
| 4 | Flink SQL plus one Java job | SQL where enough; Java only for state and timers | All Java; PyFlink; Spark |
| 5 | Flink 2.3.1, not 2.4.0 | Iceberg 1.12 supports Flink up to 2.3 | Flink 2.4.0 |
| 6 | Kafka 4.3.x, not 4.4 | Debezium 3.7 is built and tested on Kafka 4.3.1 | Kafka 4.4 |
| 7 | Debezium 3.7, not 3.8 | 3.8 is still in beta | Debezium 3.8 beta |
| 8 | Iceberg format v2 | v3 engine support is still uneven | Format v3 |
| 9 | Lakekeeper catalog | Lighter on a 16 GB laptop; REST spec makes switching a config change | Polaris |
| 10 | SeaweedFS | MinIO repository archived in April 2026 | MinIO |
| 11 | Postgres for serving | One fewer service; transactional versioned upserts | Redis |
| 12 | Ledger loop through Kafka | Each job keeps simple checkpoints | Recon feedback inside one job |
| 13 | Bronze Iceberg as rebuild source | Kafka keeps 7 days; audit needs 13 months | Long Kafka retention |
| 14 | No customer personal data | Keeps privacy scope minimal | Storing customer details |
| 15 | No Great Expectations or Soda | dbt tests and reconciliation already cover quality | Extra quality tool |

Data profiling added four decisions (section 3): orders are generated from Olist templates rather than replayed, because Meridian’s volume is about 200 times Olist’s; DCs are assigned by customer region, because 71% of Olist seller volume sits in one state; ABC classes use cumulative volume (80/15/5); the template window is June 2017 to August 2018.

### Sources

- [Apache Flink blog: Flink 2.4.0, 2.3.1 and the Java4Shell JDK advisory](https://flink.apache.org/blog/)
- [Apache Flink 2.3.1 release announcement](https://flink.apache.org/2026/12/05/apache-flink-2.3.1-release-announcement/)
- [Apache Iceberg 1.12.0 release](https://iceberg.apache.org/blog/apache-iceberg-1.12.0-release/)
- [Dremio: Iceberg 1.12.0 supported Flink and Spark lines](https://www.dremio.com/blog/apache-iceberg-1-12-0-whats-new-breaking-changes-and-upgrade-guide)
- [Debezium 3.7 release notes](https://debezium.io/releases/3.7/release-notes)
- [Debezium 3.8 release notes](https://debezium.io/releases/3.8/release-notes)
- [IHL Group: 2026 inventory distortion study](https://www.ihlservices.com/product/inventory-distortion/)
