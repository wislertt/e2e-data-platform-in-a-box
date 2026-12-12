# 05: Platform core up, RustFS passes conformance

**What to build:** One `bake` command brings up the platform core from the pinned versions: the object store (RustFS), Polaris and its Postgres. Terraform `core` creates every bucket and the Postgres roles, with its state in the object store and locking on. Two idempotent `bake` steps finish the setup: the store's IAM (users, policies, STS roles) through the RustFS adapter, and Polaris's catalog `pay`, its six namespaces, the `sa-*` principals and their grants through Polaris's REST API. A conformance suite proves the store meets the S3 contract the platform relies on.

Blocked by: 03

Status: resolved

- [x] Buckets follow `bkt-<env>-pay-<prefix>[-<platform>]-<suffix>` with the fixed suffix from config, one per data prefix plus `-mart-ml-`, `-log-airflow-`, `-exp-site-` and `tfstate`.
- [x] Buckets are created through the `hashicorp/aws` provider against the store's S3 endpoint; `bake` creates the state bucket before the first `init`.
- [x] Running the core setup twice is a no-op (Terraform plan empty, setup steps report nothing changed).
- [x] Each namespace's location is its prefix's bucket; credential vending goes through the store's STS.
- [x] The store is chosen by the `OBJECT_STORE` setting, default `rustfs`; store-specific code lives only in the RustFS adapter.
- [x] The conformance suite passes against RustFS: buckets, a refused second conditional PUT, STS credentials scoped to one location, a Polaris write and read, two concurrent Terraform operations blocking each other.
- [x] If RustFS fails a must-pass item, the ticket stops and reports it (the fallback is swapping the primary, decided with the developer).

## Comments

- `bake up` runs the steps `images-env`, `store-and-postgres`, `state-bucket`, `terraform-core`, `store-iam`, `polaris` and `polaris-setup`; a setup step with nothing to do shows as skipped with `nothing changed`. `bake down [--volumes]` stops it.
- `bake conformance` runs `tests/conformance/` against a throwaway core (Compose project `e2e-conformance`); RustFS 1.0.7 passed every item, so no store swap is needed.
- Terraform `core` creates the buckets, the `sa_polaris` role, the `polaris` database and `polaris_schema`; the Airflow role waits for P1.
- Polaris needs the catalog property `polaris.config.namespace-custom-location.enabled` for namespaces in their own buckets. Principals get fixed local credentials through `POST /principals/{name}/reset`, so engines need no credentials file carried between stages.
- `IMAGE_REGISTRY=upstream` pulls the pinned upstream refs until the GHCR mirror has run.
