# Data contract

Maintained by its-keiko. The README stays simple; backend data lives in `data/`.

## Files

- `data/programs.json`: active entries, including community-reported hidden entries.
- `data/paused.json`: paused entries, kept separate and never reactivated automatically.
- `data/manifest.json`: counts and the programs checksum.
- `data/scam-flags.json` and `data/scam-list.json`: community-reported flags and cache.
- `data/audit-report.json`: audit evidence and data quality counts.
- `data/scores.json`: Program Score, reward 40 + safe harbour 25 + contact 15 + active 10 + table depth 10. Hidden flagged entries are excluded from visible rankings.
- `data/stats.json`, `data/picks.json`, `data/records.json`, `data/filters.json`: generated backend views.
- `data/growth-history.json`, `data/reward-history.json`: dated snapshots.
- `data/i18n.json`, `data/sync.json`, `data/backup.json`, `data/health.json`: labels, count sync, file hashes and health.
- `data/collector-state.json`, `data/collector-changes.json`, `data/discovery-state.json`, `data/recheck-state.json`: machine state.

## Schema rules

- Company names and canonical https URLs are required for visible entries.
- No duplicates across active and paused entries.
- `first_seen_at` is never overwritten.
- New entries are newest first.
- `safe_harbour` is the only stored safe-harbour field: `full`, `partial`, or `unknown`. Do not store `safe_harbor`.
- `rewards` is published tier text, or null when that text was not captured. `payout_table`, `min_payout`, `max_payout` and `currency` are the numeric projection when the text parses to one amount and one currency. Unknown stays null, never 0. A non-zero `payout_table` with null `rewards` is numeric-only evidence, not a second editable reward.
- Counts in the manifest, stats, audit, website bundle, scores and README are projections of `programs.json` and `paused.json`. Active is the number of records with `status: active`, not a hand-written total.
- Hidden entries require a community-reported reason, evidence URL and report date.
- Shared hosts such as GitHub, Google Docs and bounty platforms are excluded from domain matching.

## Operations

- Discover screening runs every five minutes when GitHub schedules allow it.
- The collector runs daily at 03:17 UTC and only reads `security.txt` and official company bounty pages.
- Backend generation runs daily; audit runs weekly and on demand.
- Bot commits happen only when data changes, one English commit per changed run.
- A failed collector stops before commit so previous data stays intact.
- External Cloudflare or website triggers are not claimed as moved without separate proof.

## CLI examples

```sh
python3 .github/scripts/backend.py search kraken
python3 .github/scripts/backend.py top --limit 10
python3 .github/scripts/backend.py score kraken
python3 .github/scripts/backend.py filter full
python3 .github/scripts/machine.py audit
```

## Release readiness

No release, tag or package is published without an explicit version decision. The list, audit report and generated backend files are ready to be tagged when that decision is made.
