# CDEBite Unified Data Platform

## Management presentation

Use this document as the slide outline or import it into PowerPoint/Google Slides.

---

## Slide 1: CDEBite Unified Data Platform

- Consulting Data Engineer capstone
- Supabase, AWS S3, and Google Sheets
- Unified lake, warehouse, dbt models, and analytics

## Slide 2: Business problem

- Order profitability is distributed across payments, refunds, commissions, discounts,
  and courier costs.
- Delivery delays cannot be attributed reliably to restaurant, courier, congestion, or
  dispatch coverage.
- Marketing lacks trustworthy funnel and promotion repeat-use reporting.
- Manual formats and late or duplicate data create reconciliation friction.

## Slide 3: Solution architecture

Supabase, S3, and Google Sheets feed a Python ingestion package and Parquet lake.
DuckDB provides local validation while Snowflake serves cloud analytics. dbt produces
trusted staging, core, and reporting models under Airflow.

## Slide 4: Data platform components

- Incremental Postgres watermarks
- Manifest-based S3 telemetry extraction
- Snapshot extraction for operational sheets
- Metadata-rich raw Parquet
- Snowflake/DuckDB warehouse loading
- dbt transformations and reconciliation tests
- Airflow scheduling, retries, alerts, and operational controls

## Slide 5: Unified data model

- Dimensions: date, customer, restaurant, courier, promotion
- Facts: orders, order items, payments, GPS deliveries, app events, courier shifts,
  and support tickets
- Reporting: profitability, funnel, promotion effectiveness, courier, restaurant,
  and delivery performance

## Slide 6: Trust and quality controls

- Source presence checks
- Order amount reconciliation
- Margin component reconciliation
- Refund limits
- Ordered delivery timeline validation
- Watermark overlap and key deduplication
- Late S3 partition handling
- Idempotent lake and warehouse writes

## Slide 7: Engineering reliability

- Daily Airflow schedule with a single active run
- Three retries with exponential backoff
- Task execution limits
- DuckDB pool serialization
- Raw lake load metadata
- Failure notifications through Slack
- Docker deployment
- Terraform-managed infrastructure
- GitHub CI/CD

## Slide 8: Business outcomes

- Faster and more accurate contribution-margin reporting
- Ability to separate restaurant, courier, and network delay drivers
- Promotion repeat-use and app-funnel visibility
- Traceable reconciliation from raw sources to reporting marts
- Repeatable and auditable reporting refreshes

## Slide 9: Recommendations

1. Assign source owners and agreed freshness targets.
2. Publish a single promotion and discount definition.
3. Track refund and dispute reason codes consistently.
4. Standardize timestamps and identifiers at source.
5. Establish warehouse usage and cost dashboards.
6. Promote data-quality severity into Airflow alert routing.
7. Add BI semantic definitions over the reporting marts.

## Slide 10: Next 30 days

- Complete live credential setup
- Apply the Terraform platform
- Run live source extraction and warehouse loads
- Validate production row counts and freshness
- Publish dbt documentation and lineage
- Deliver reporting extracts or dashboards
- Record an operational handover
