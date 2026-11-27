# Tasks

## 1. Observation mapping

- [x] 1.1 Add platform metric definitions and deterministic observation ID generation; verify Roblox and Fortnite metric mapping tests, including separate `likes` and `recommendations` keys.
- [x] 1.2 Map expected, absent, null, zero, and invalid metric values with provenance and timestamps; verify unit tests cover each value state and deterministic replay.

## 2. Collection outcomes

- [x] 2.1 Build outcomes from collection metadata, successful item counts, and request/item failures; verify tests cover success, partial, failed, scopes, and lifecycle timestamps.
- [x] 2.2 Run focused mapping tests and strict OpenSpec validation; verify both pass without importing SQLAlchemy or changing production collectors.
