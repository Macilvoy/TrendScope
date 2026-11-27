# Tasks

## 1. Collector results and failures

- [x] 1.1 Add expected metric keys to normalized results and structured per-collector failures; record swallowed Roblox and Fortnite HTTP/status failures, with mocked tests proving failures are retained and collection continues where it does today.

## 2. Pipeline integration

- [x] 2.1 Map normalized metrics before projecting them to existing snapshots; add temporary-database tests for Roblox values, Fortnite recommendations, missing values, same-hour deduplication, source, and raw payload preservation.
- [x] 2.2 Build collection outcomes and surface request/item failures in existing run fields and logs; add tests for success, partial, failed, watched refresh exceptions, and unchanged API response shapes.

## 3. Documentation and regression checks

- [x] 3.1 Update current status, collection-pipeline and data-contract knowledge, and handoff; verify links and documented production limits.
- [x] 3.2 Run focused collector and API tests plus strict OpenSpec validation; verify no model/schema changes and no live provider requests.
