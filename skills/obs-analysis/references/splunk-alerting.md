# Splunk saved-search alerting

Apply the [parent alerting and paging rules](../SKILL.md#2-alerting-slisslos-and-scheduled-work-freshness).

## Scheduled-alert contract

```ini
# Five-minute window with a 2m indexing-lag offset (size from _indextime - _time).
cron_schedule = */5 * * * *
dispatch.earliest_time = -7m@m
dispatch.latest_time = -2m@m
```

- Handle late arrivals with bounded overlap/deduplication; check skipped runs and event-time gaps
  before claiming complete coverage. **Timezone:** Splunk Cloud evaluates cron in UTC; Splunk
  Enterprise uses the search head's timezone.
- In `savedsearches.conf`, use `counttype = number of events` with `relation` and `quantity`
  for a count threshold. For unconditional actions use `counttype = always` alone. For a custom
  search use `alert_condition` alone and trigger on non-empty results. Omit `counttype`,
  `relation`, and `quantity` in that case. Keep REST parameters such as `alert_type`,
  `alert_comparator`, and `alert_threshold` out of the file.

## Throttling

```ini
alert.digest_mode = 0
alert.suppress = 1
alert.suppress.period = 30m
alert.suppress.fields = service,alert_type
```

Field-based suppression works only on per-result alerts (`alert.digest_mode = 0`); digest alerts
throttle by time alone, muting other services. `alert.suppress.group_name` shares suppression only
across alerts with the same user owner. Compare suppression duration against runbook escalation
timelines so continuing burn is not hidden.

## Actions and verification

- **Webhook and email.** In `alert_actions.conf` configure `[webhook]` with `enable_allowlist = true`
  and restrictive `allowlist.*` entries for approved receivers. An enabled but empty list allows
  every URL. Verify the effective matches before enabling delivery. Restrict email domains and
  redact results and notifications.
- Verify trigger, per-alert/group throttling, and actual notification delivery (and coordinate with
  Moogsoft/correlation layers so suppression does not hide a storm twice).
