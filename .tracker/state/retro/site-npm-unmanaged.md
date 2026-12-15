# The site's npm dependencies are unmanaged

- **Automated checks**: Renovate's `enabledManagers` in `.github/renovate.json5` leaves `consumer/site`'s npm dependencies unmanaged, no `bake update` step covers them, and no lint step validates the Renovate config.

Seen: 2026-12-15
Missed: 0
