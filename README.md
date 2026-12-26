<img src="docs/assets/hero.svg" alt="selfhosted-bounty" width="880">

<table>
<tr>
<td width="190" valign="top"><img src="docs/assets/logo.png" alt="its-keiko logo" width="170" height="170"></td>
<td valign="center"><h1>Find a paid program</h1><img alt="Paid, self-hosted bug bounty programs, checked against official company pages, read the scope before testing" src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=19&duration=3200&pause=1100&color=7d8a99&center=false&vCenter=true&width=760&height=36&lines=Paid%2C+self-hosted+bug+bounty+programs;Checked+against+official+company+pages;Read+the+scope+before+testing"></td>
</tr>
</table>

[![Active programs](https://img.shields.io/badge/active%20programs-181-3f5f5b)](data/manifest.json)
[![Visible active programs](https://img.shields.io/badge/visible%20active%20programs-177-6f8a77?style=flat-square)](data/scam-flags.json)
[![Full safe harbour](https://img.shields.io/badge/full%20safe%20harbour-80-475569)](data/manifest.json)

<p align="center"><a href="#snapshot">Snapshot</a> · <a href="#rewards">Rewards</a> · <a href="#fresh-5">Fresh 5</a> · <a href="#how-we-check">How we check</a> · <a href="#program-score">Program Score</a> · <a href="#quick-start">Quick start</a> · <a href="#data-files">Data files</a> · <a href="#record-fields">Record fields</a> · <a href="#host">Host</a> · <a href="#corrections">Corrections</a> · <a href="#support">Support</a> · <a href="#licence">Licence</a></p>  > [!IMPORTANT]

> [!IMPORTANT]
> This list only helps you find programs. It is not a bug bounty program, so please do not send reports here. Send each finding directly to the company through its official page, and stay within its scope and rules.

## Snapshot

Active programs: 181, visible active programs: 177, hidden community-reported programs: 4, full safe harbour: 80.

Generated `2026-12-26T21:49:18Z` from [`data/programs.json`](data/programs.json) and [`data/paused.json`](data/paused.json). The figures below are a projection, not a second copy.

| Population | Programs | Full safe harbour | Partial | Unknown |
|---|---:|---:|---:|---:|
| Active programs | 181 | 80 | 19 | 82 |
| Visible active programs | 177 | 80 | 19 | 78 |
| Hidden community-reported programs | 4 | 0 | 0 | 4 |
| Paused programs | 152 | 77 | 26 | 49 |
| Total records | 333 | | | |

<!-- community-reported-hidden -->
> Community-reported safety note: 4 active entries are hidden from the visible list because they match community scam reports. They stay in the data with a specific reason, evidence link, and report date in [data/scam-flags.json](data/scam-flags.json); do not work on hidden entries.

[`data/manifest.json`](data/manifest.json) checksum `db3557f8548c79ab2bea3d71fcdfc406d15a772e6c75a21303776880b664472b` for `data/programs.json`.

## Rewards

A published table is a set of tiers with amounts. Unknown means the program did not publish a figure we could store. It is not zero and it is not "no reward".

| | Active programs |
|---|---:|
| Published reward table | 168 |
| Reward unknown | 13 |
| Min and max both known | 167 |
| Highest known max | $1,500,000 |
| Total active | $6,393,521 |

Currencies, as published, with no conversion: USD 158, EUR 9, GBP 1.

Definitions, computed from active records (hidden ones included):

- **Published reward table**: at least one tier above zero in `payout_table`. Every other active record counts as reward unknown.
- **Highest known max**: largest `max_payout` among visible records.
- **Total active**: sum of each record's `max_payout`. Records marked `max_status: unconfirmed` (Yammer, ClickTime) add nothing. It adds different currencies at face value (€60,124, £12,777, $6,320,620), so it is an indicator, not a dollar amount or a prize pool.
- **Full safe harbour**: records whose `safe_harbour` is `full`.

## Fresh 5

Newest visible programs by `added_at_utc`.

| | Company | Max reward | Safe harbour | Official page |
|---|---|---|---|---|
| 1 | Etherscan | $3,000 | unknown | https://etherscan.io/bugbounty |
| 2 | Idena | Discretionary | unknown | https://www.idena.io/contribute |
| 3 | childcare.co.uk | Discretionary | unknown | https://www.childcare.co.uk/responsible-disclosure-policy |
| 4 | TryHackMe | $1,000 | unknown | https://help.tryhackme.com/en/articles/6495946-the-bug-bounty-program |
| 5 | Mollie | Unknown | unknown | https://www.mollie.com/legal/responsible-disclosure |

## How we check

- Programs are self-hosted and paid. Platform-hosted listings are not added.
- Reward, scope and safe harbour come from the official company page. Missing detail stays `unknown` or null.
- `safe_harbour` is the only safe-harbour field: `full`, `partial`, or `unknown`.
- Hidden entries keep a community-reported reason, evidence URL and report date.
- This README, the manifest, stats, audit, website bundle and scores are regenerated from the two record files. Hand-edited numbers fail validation.

## Program Score

Visible programs only. Hidden entries are not ranked. Unknown reward scores 0, not a partial reward. Unknown safe harbour scores 0.

| Part | Points |
|---|---:|
| Published reward tier | 40, else 0 |
| Safe harbour full / partial / unknown | 25 / 10 / 0 |
| Contact published | 15, else 0 |
| Active | 10 |
| Table depth | 2 per published tier, max 10 |

Visible programs scored: 177. Average score: 81.66.

| | Company | Score | Reward | Safe harbour | Depth |
|---|---|---:|---:|---:|---:|
| 1 | Onidel | 100 | 40 | 25 | 10 |
| 2 | 1099Policy | 98 | 40 | 25 | 8 |
| 3 | Abusix | 98 | 40 | 25 | 8 |
| 4 | Aghanim | 98 | 40 | 25 | 8 |
| 5 | AlgoNexus | 98 | 40 | 25 | 8 |

## Quick start

`data/programs.json` is a JSON array.

```bash
curl -fsSL https://raw.githubusercontent.com/itskeiko/selfhosted-bounty/main/data/programs.json -o programs.json

# How many programs are in this file?
jq 'length' programs.json

# Active programs with a defined scope
jq -r '.[] | select(.status == "active" and .scope == "defined") | "\(.company)\t\(.url)"' programs.json

# Find a company by name (replace "example")
jq '.[] | select(.company | test("example"; "i"))' programs.json
```

Check [`data/manifest.json`](data/manifest.json) before quoting a count or a checksum.

## Data files

| File | Role |
|---|---|
| [`data/programs.json`](data/programs.json) | Authoritative active records, including hidden ones |
| [`data/paused.json`](data/paused.json) | Authoritative paused records |
| [`data/manifest.json`](data/manifest.json) | Projection: time, counts, safe harbour, rewards, checksum |
| [`data/stats.json`](data/stats.json) | Same counts and reward summary |
| [`data/audit-report.json`](data/audit-report.json) | Same counts, plus audit errors |
| [`data/website.json`](data/website.json) | Same counts and the record bundle for the site |
| [`data/scores.json`](data/scores.json) | Program Score projection for visible programs |
| [`data/source.json`](data/source.json) | Provenance of the copied list; counts follow the manifest |
| [`data/evidence.json`](data/evidence.json) | Evidence behind records |
| [`docs/FIXES.md`](docs/FIXES.md) | Notes on fixes that still need a human decision |

## Record fields

| Field | Meaning |
|---|---|
| `company` | Company running the program |
| `url` | Official program page |
| `contact` | Published reporting contact, when available |
| `program_type` | For example, `bounty` |
| `status` | `active` in the active file, `paused` in the paused file |
| `scope` | `defined`, `not-defined`, or `unknown` |
| `safe_harbour` | `full`, `partial`, or `unknown`. The only safe-harbour field |
| `rewards` | Published tier text, or null when the sentence was not captured |
| `payout_table` | Highest published figure per tier; filled from `rewards` when no number is stored |
| `max_status` | `unconfirmed` when a tier amount is recorded but no maximum is confirmed; otherwise absent |
| `reward_type` | `discretionary` when the official page says so without amounts; otherwise absent |
| `min_payout` / `max_payout` | Lowest non-informational tier and highest tier, or null |
| `currency` | Currency of those amounts, or null. No conversion is applied |
| `identity_verification` | Published requirement, or `unknown` |
| `added_at_utc` / `first_seen_at` | When it joined the list |
| `last_checked` | When the official page was last checked |

`unknown` and null mean **not published**. They do not mean allowed, unpaid, or unsafe. Re-read the official page before testing.

## Host

The list is JSON. Clone it, serve the folder, and pull when you want newer records.

```bash
git clone https://github.com/itskeiko/selfhosted-bounty.git
cd selfhosted-bounty
python3 -m http.server 8000
# http://localhost:8000/data/programs.json
```

You are welcome to build your own search on top. Credit this list when you share it. Each regeneration refreshes the manifest checksum.

## Corrections

Found a closed program, a changed scope, or a self-hosted bounty we missed? Open an issue with:

1. The company and the record `url`.
2. The official page that shows the change.
3. What should change: status, scope, contact, safe harbour, reward, or another field.

Do not send vulnerability reports here.

## Support

Sponsor slots are empty on purpose. A name is added only when someone actually sponsors the list. No sponsor is implied.

| Slot | Sponsor |
|---|---|
| Infrastructure | _open_ |
| Research | _open_ |
| Community | _open_ |

`.github/FUNDING.yml` points at the maintainer GitHub account (`github: itskeiko`). That is a funding link, not a filled sponsor slot.

Corrections are not paid support. Use a correction issue. Vulnerability reports still go to the company.

## Licence

© 2026 selfhosted-bounty. This list helps hunters find paid bug bounty programs companies run themselves. Every program is carefully filtered and checked on official pages for rewards, scope, contact, safe harbour, and identity rules where published.

You may use it for personal, non-commercial research and share small excerpts with credit and a link back. Please ask first before commercial use, bulk scraping, mirroring, or publishing it as a competing list.

This is a helper list, not a bounty program. It does not accept vulnerability reports and does not give permission to test. Always read the official program page and stay within its scope and rules.

<div align="center">

<img src="docs/assets/footer-logo.png" alt="" width="32"><br>
<small>Spend less time searching, more time hunting your next target.</small><br>
<small>its-keiko</small>

</div>
