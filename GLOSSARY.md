# Glossary

The words this repo uses for its domain. Write each term as its name in bold with a colon, a definition of one or two sentences on the next line, and an optional `_Avoid_:` line naming the synonyms not to use.

**Data engineering** holds the words a real payments business and its data platform use. **In the box** holds the words this repo needs only because the platform runs in a box, each naming the real-world practice it stands in for. Tools and implementation live in the [architecture](docs/reference/architecture.md), not here.

## Data engineering

### Ownership

**Generation**:
The source systems that create data while running the business; in real life another team owns them.
_Avoid_: source layer, upstream

**Producer**:
The data platform: it turns generated data into data products. Not a message-queue producer.
_Avoid_: pipeline (for the whole platform)

**Consumer**:
Whatever uses the data products: a public site, analysts, a fraud model, a question-answering tool.
_Avoid_: downstream, client

**Undercurrent**:
A concern under generation, producer and consumer alike, such as orchestration, data management, observability, security and the platform itself.

**Business unit**:
The part of the company that owns a set of data and the resources holding it, identified by a short code that every resource name carries. This repo has one, payments (`pay`).
_Avoid_: domain, line of business

**Data product**:
A dataset the producer publishes for consumers, with an owner, a contract and a stated grain.
_Avoid_: dataset (when the published product is meant)

### Time

**Logical date**:
The UTC calendar day of data a run processes. It is given to the run as input, never read from the wall clock, so a rerun of the same logical date gives the same result. An orchestrator's own run date can differ: under a bare daily trigger, Airflow's `logical_date` is the run day, not the day of data.
_Avoid_: business day, run date, today

**Business day**:
A working day on a named calendar, such as a TARGET day, on which the ECB publishes its reference rates. A day off that calendar has no new rate.
_Avoid_: logical date (for the day a run processes)

### Business

**Payment**:
One attempt by a customer to pay a merchant with a card, in any currency.

**Refund**:
Money returned to the customer for an earlier payment.

**Settlement**:
The transfer of a payment's funds to the merchant.

**Card**:
The payment card a customer pays with. Its card number is sensitive data.

**Merchant**:
The business a payment pays. It has a risk category that can change over time.

### Fraud

**Fraud rule**:
A fixed, hand-written condition over recent payments that raises a fraud alert when it matches.

**Fraud score**:
The fraud model's estimate, at payment time, of how likely a payment is fraud.

### Run outcomes

**External feed**:
An optional source outside the business's control, such as a market trade feed. A run does not depend on it.

**Degraded source**:
An external feed that was unreachable for a logical date. The run marks it and stays green.

**Dead letter**:
A single record that failed parsing or validation, set aside for replay instead of dropped or failing the run.
_Avoid_: error record, poison message

**Quarantined day**:
A logical date whose audit failed, so it is not published; consumers keep the previous day and the site marks it.

### Environments

**Environment**:
An isolated copy of the platform with its own data, where code runs at one step on its way to production: development, a production-like candidate, or production itself.
_Avoid_: stage (a stage is a group of services in one run)

**Environment lock**:
A claim one change holds on an environment, so no other change deploys to it until the claim is released.
_Avoid_: env lock, deploy lock

**Sensitive data boundary**:
The line inside which real customer data may live. Production and any environment holding an unmasked copy of it sit inside; every other environment holds only masked data.

**Environment refresh**:
Copying production's source data into another environment, so that environment's pipelines run on production-like data. Its two kinds are the replicator and the masker.
_Avoid_: test data management

**Replicator**:
The environment refresh that copies production's source data unchanged, into an environment inside the sensitive data boundary.

**Masker**:
The environment refresh that copies production's source data with sensitive fields replaced, into an environment outside the sensitive data boundary, keeping joins and fraud patterns intact.
_Avoid_: anonymiser, scrubber

**Stress run**:
A manual run at amplified volume or event rate, to find where a single node stops coping.
_Avoid_: load test

### Data classes

**Data prefix**:
The short class name every dataset carries on every surface: `raw`, `int`, `stg`, `fact`, `dim` or `mart`, plus `log` for operational logs and `exp` for data packaged to leave the platform. It says what the data holds and whether it is the single source of truth.
_Avoid_: layer, tier (as names), bronze, silver, gold (except as the concept)

**Single source of truth**:
The datasets whose contents are the agreed truth for their entities: those with the data prefix `stg`, `fact` or `dim`. `raw` is the landed source, kept so the truth can be rebuilt, and `mart` is derived from it.
_Avoid_: golden record, master data

## In the box

**Fraud label**:
The simulator's ground-truth mark on a payment it planted as fraud; fraud rules and fraud scores are judged against it. In real life the label comes later, from chargebacks and investigations.
_Avoid_: ground truth (alone), fraud flag

**Scenario**:
A dated business event the simulator plans, such as late data or a fraud ring, with an expected outcome that a test checks. In real life these events arrive unplanned, as incidents and changes.

**Scenario calendar**:
The dated list of scenarios; the daily production run meets them in date order. In real life there is no calendar, only the history of incidents.

**Stage**:
A group of services that must run at the same time because they talk to each other; a run brings up one stage at a time, does its step of the logical date and stops it. In real life these services run all the time, side by side.
_Avoid_: environment, phase

**Seed**:
The fixed starting data and random seed the platform's data is generated from, so a run with no saved state rebuilds the same history. In real life production's own history is the starting point.
