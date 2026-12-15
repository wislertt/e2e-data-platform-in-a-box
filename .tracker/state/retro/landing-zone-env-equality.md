# Comparing a GcpLandingZoneEnv to a string never matches

- **Coding standards**: `GcpLandingZoneEnv("d") == "d"` is false and `match env: case "d"` never matches (`BaseEnv.__eq__` requires the same type); code goes through `object_store.env_code`.

Seen: 2026-12-15
Missed: 0
