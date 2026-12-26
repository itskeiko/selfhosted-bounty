# What to fix so the new repo has no mistakes

1. Regenerate derived files (README counts, manifest hash, quality, website, profile) in the same PR; stale derived files fail validation.
2. Use UTC dates for last_checked; a local WIB date can be a future date in UTC and fail validation.
3. min_payout must equal the lowest payout tier; an information amount is not a tier.
4. Never set identity_verification to required without an evidence record; keep unknown otherwise.
5. Fill reward, scope, and safe harbour only from the official company page; unknown stays unknown.
6. Fix dead links to the canonical official URL (apex vs www, moved paths); pause only after two consecutive weekly checks.
7. Prove Discover accepts new programs with gate tests (verified self-hosted, payment promise); log rejection reasons, never lower the gate to force acceptance.
8. Serialize data-write workflows with a queue, not cancel-in-progress; triggering many workflows must not cancel Backfill, Collector, or Recheck.
9. Make regeneration branch-aware; workflow_dispatch and README updates must not silently reset to main and ignore a PR branch.
10. Bot pushes with GITHUB_TOKEN do not trigger validation; require green PR checks before merge and approve bot runs explicitly.
11. Keep README, profile, and website counts generated from one data source and sync them after every merge.
12. English only in the repo; commit messages are descriptive English that say what was updated, never just the project name; merge green only.
13. No README-Security and no SECURITY.md intake; this is not a bounty program, report bugs directly to the company.
14. Keep the data dictionary in sync with the schema (payout_table, scope, safe_harbor, identity_verification).
15. Auto-update or close stale issues after link checks; old counts and already-fixed paths must not stay listed as dead.
16. Collector, Recheck, and Backfill read official pages only, never platform mirrors; document currency conversion for non-USD rewards.
17. Record provenance for copied data: source repo, source commit, copied_at_utc, and SHA-256. Do not copy history, secrets, or workflows blindly.
