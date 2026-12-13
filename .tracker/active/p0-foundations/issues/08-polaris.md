# 08: Polaris

**What to build:** Polaris on its Postgres, and an idempotent `bake` step through its REST API that creates the catalog `pay`, its six namespaces (each located in its prefix's bucket), the `sa-*` principals and their grants, with credential vending through the store's STS.

Blocked by: 07

Status: needs-triage

- [ ] A rerun of the setup step reports nothing changed.
- [ ] A table written through Polaris with vended credentials reads back.
- [ ] Each deploy to `d`, `n` and `p` brings up the full core.
