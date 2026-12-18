# Error budgets and multi-window burn-rate alerting

## Error-budget arithmetic

Express the SLO as a ratio (`99.9% = 0.999`). Use the allowed error ratio `E = 1 - SLO`
for both budgets and burn-rate thresholds. Keep each budget in its SLI's units.

- **Time-based (`bad_minutes`):** `budget_minutes = E * window_minutes` (40,320 minutes in
  28 days or 43,200 in 30 days).
- **Request-based (`bad_events`, `total_events`):** `budget_requests = E * total_events`,
  `remaining = budget_requests - bad_events`. Preserve exact fractional request budgets (e.g.,
  `99.9%` over `600` requests → `budget = 0.6 failed requests`) and report
  `additional whole failures permitted (fixed denominator) = max(0, floor(remaining))` (`[ok]` when
  `remaining > 0`, `[EXHAUSTED]` when `remaining == 0`, `[OVER BUDGET]` when `remaining < 0`).

## Google SRE Workbook 30-day multi-window burn-rate pairs

Use the windows and thresholds from the service's reviewed SLO rule.

| Long window | Short window | Burn rate (`B`) | Estimated 30-day budget consumption at threshold | Error-ratio threshold (`B * E`) | Action |
|---|---|---|---|---|---|
| `1h` | `5m` | `14.4` | 2% | `0.0144` at 99.9% SLO | `PAGE (fast burn)` |
| `6h` | `30m` | `6.0` | 5% | `0.0060` at 99.9% SLO | `PAGE (slow burn)` |
| `24h` (`1d`) | `2h` | `3.0` | 10% | `0.0030` at 99.9% SLO | `TICKET` (or slow page) |
| `3d` | `6h` | `1.0` | 10% | `0.0010` at 99.9% SLO | `TICKET (slow leak)` |

For request-based SLOs, these estimates assume uniform traffic. When the full period's request
budget is known and positive, divide the long window's bad requests by that budget to get
the actual share consumed.
Report current burn rate and remaining budget separately.

## Verdict boundary

Each pair triggers its action only when both window error ratios reach `B * E`.
Never combine windows from different pairs. If only the short window crosses, recheck.
A long-only breach cannot establish recovery. Assess remaining budget separately.
If `B * E > 1`, choose a reachable pair.
