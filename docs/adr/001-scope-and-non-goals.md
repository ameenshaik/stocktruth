# ADR 001: Scope and non-goals

- **Status:** Accepted
- **Date:** 2026-12-31
- **Decider:** Ameen Shaik

## Context

StockTruth is a portfolio streaming data platform built in about 10 weeks at 8 to 10 hours a week, on a
16 GB laptop, for under $20 a month. Projects like this usually fail by building many layers to 80% and
never shipping one complete, demonstrable story.

The platform needs an explicit boundary so every later decision can be checked against it, and so the
work can be cut in a known order if time runs short.

## Decision

StockTruth answers one question for a fictional US online retailer (Meridian Goods, 5 DCs, ~2,000 SKUs):
**how many units of this SKU can we promise from this DC right now, and can we prove the number is right?**

**In scope**

- Available-to-promise (ATP) per SKU and DC, served through an API
- Checkout holds with expiry, allocation and release, receipts, shipments, returns with inspection, adjustments
- An append-only inventory ledger: every quantity change traceable to a source event
- Cycle-count reconciliation, with variances classified by root cause
- KPIs: freshness, inventory record accuracy, oversell rate, phantom out-of-stocks, shrinkage
- Audit history for 13 months, and reprocessing of history after a logic fix

**Out of scope**

- Demand forecasting and replenishment or purchase-order planning
- Pricing and promotions
- Sourcing optimization: each order ships from one DC, chosen by customer region
- Store inventory and buy-online-pick-up-in-store
- Transfers between DCs (stretch goal only)
- Customer personal data of any kind

**Releases**

| Release | Theme | Scenarios |
| --- | --- | --- |
| V1 | Correct availability, proven against physical counts | S2, S3, S4, S6 |
| V2 | Explain every discrepancy | S1, S5, S7, S9 |
| V3 | Stress, reprocessing, the freshness-vs-buffer experiment, AWS | S8, S10 |

If time runs short, cut in this order: the AWS phase, then Trino (keep DuckDB), then the schema-evolution
drill. Never cut the crash test, reconciliation, or the freshness-vs-buffer experiment.

## Consequences

- **Positive:** every component maps to a requirement; V1 alone is a complete story (correct availability
  proven against counts); scope creep has a written test to fail.
- **Negative:** orders never split across DCs, so multi-DC fulfillment is not demonstrated; safety buffers
  are static configuration rather than forecast-driven.
- **Revisit:** DC transfers once V3 is done; split orders only if a future project needs sourcing logic.

## Alternatives considered

- **Include sourcing optimization (choosing the best DC per order).** Rejected: it is an optimization
  problem, not a data engineering one, and would take weeks from the streaming core.
- **ATP without reconciliation.** Rejected: reconciliation against physical counts is what makes the
  project distinctive; without it StockTruth is a running total.
- **Include demand forecasting to drive buffers.** Rejected: a data science project in its own right;
  the freshness-vs-buffer experiment shows the business value of fresh data without it.

## References

- Design specification: [docs/design-spec/README.md](../design-spec/README.md), sections 4 and 5
