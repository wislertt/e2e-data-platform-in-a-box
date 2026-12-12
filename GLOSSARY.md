# Payments data platform

The words for a payments business and the data platform that serves it. Tools and implementation live in `docs/reference/architecture.md`, not here.

## Ownership

**Generation**:
The source systems that create data while running the business; in real life another team owns them.
_Avoid_: source layer, upstream

**Producer**:
The data platform: it turns generated data into data products. Not a Kafka producer.
_Avoid_: pipeline (for the whole platform)

**Consumer**:
Whatever uses the data products: the public site, analysts, the fraud model, Text-to-SQL.
_Avoid_: downstream, client

**Undercurrent**:
A concern under generation, producer and consumer alike, such as orchestration, data management, observability, security and the platform itself.

**Data product**:
A dataset the producer publishes for consumers, with an owner, a contract and a stated grain.
_Avoid_: dataset (when the published product is meant)

## Business

**Business day**:
The UTC calendar day a run loads. It is the real date, given to the run as input, and a missed day is caught up one day at a time.
_Avoid_: run date, today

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

## Fraud

**Fraud label**:
The simulator's ground-truth mark on a payment it planted as fraud. Fraud rules and fraud scores are judged against it.
_Avoid_: ground truth (alone), fraud flag

**Fraud rule**:
A fixed, hand-written condition over recent payments that raises a fraud alert when it matches.

**Fraud score**:
The fraud model's estimate, at payment time, of how likely a payment is fraud.

## Scenarios

**Scenario**:
A dated business event the simulator plans, such as late data or a fraud ring, with an expected outcome that a test checks.

**Scenario calendar**:
The dated list of scenarios; the daily run in `p` meets them in date order.

## Run outcomes

**External feed**:
An optional source outside the repo's control, such as the market trade feed. A run does not depend on it.

**Degraded source**:
An external feed that was unreachable for a business day. The run marks it and stays green.

**Dead letter**:
A single record that failed parsing or validation, set aside for replay instead of dropped or failing the run.
_Avoid_: error record, poison message

**Quarantined day**:
A business day whose audit failed, so it is not published; consumers keep the previous day and the site marks it.

## Environment data

**Sensitive data boundary**:
The line inside which real customer data may live: `p` and `n` are inside, `d` is outside.

**Replicator**:
What copies `p`'s source data to `n` unchanged.

**Masker**:
What copies `p`'s source data to `d` with sensitive fields replaced, keeping joins and fraud patterns intact.
_Avoid_: anonymiser, scrubber

**Stress run**:
A manual run into `n` at amplified volume or event rate, to find where a single node stops coping.
_Avoid_: load test
