# 05: Platform core up, RustFS passes conformance

**What to build:** One `bake` command brings up the platform core from the pinned versions: the object store (RustFS), Polaris and its Postgres. Terraform `core` creates every bucket and the Postgres roles, with its state in the object store and locking on. Two idempotent `bake` steps finish the setup: the store's IAM (users, policies, STS roles) through the RustFS adapter, and Polaris's catalog `pay`, its six namespaces, the `sa-*` principals and their grants through Polaris's REST API. A conformance suite proves the store meets the S3 contract the platform relies on.

Blocked by: 03

Status: ready-for-agent

- [ ] Buckets follow `bkt-<env>-pay-<prefix>[-<platform>]-<suffix>` with the fixed suffix from config, one per data prefix plus `-mart-ml-`, `-log-airflow-`, `-exp-site-` and `tfstate`.
- [ ] Buckets are created through the `hashicorp/aws` provider against the store's S3 endpoint; `bake` creates the state bucket before the first `init`.
- [ ] Running the core setup twice is a no-op (Terraform plan empty, setup steps report nothing changed).
- [ ] Each namespace's location is its prefix's bucket; credential vending goes through the store's STS.
- [ ] The store is chosen by the `OBJECT_STORE` setting, default `rustfs`; store-specific code lives only in the RustFS adapter.
- [ ] The conformance suite passes against RustFS: buckets, a refused second conditional PUT, STS credentials scoped to one location, a Polaris write and read, two concurrent Terraform operations blocking each other.
- [ ] If RustFS fails a must-pass item, the ticket stops and reports it (the fallback is swapping the primary, decided with the developer).
