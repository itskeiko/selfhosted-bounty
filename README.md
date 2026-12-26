<div align="center">

<img src="docs/assets/hero.svg" alt="Find paid self-hosted programs. A simple list that helps hunters find bug bounty programs companies run themselves." width="880"><br>
<img alt="Paid, self-hosted bug bounty programs, checked against official company pages, read the scope before testing" src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=19&duration=3200&pause=1100&color=7d8a99&center=true&vCenter=true&width=760&height=36&lines=Paid%2C+self-hosted+bug+bounty+programs;Checked+against+official+company+pages;Read+the+scope+before+testing">

[![Active programs](https://img.shields.io/badge/active%20programs-181-3f5f5b)](data/manifest.json)
[![Visible active programs](https://img.shields.io/badge/visible%20active%20programs-177-6f8a77?style=flat-square)](data/scam-flags.json)
[![Full safe harbour](https://img.shields.io/badge/full%20safe%20harbour-80-475569)](data/manifest.json)
 

[Quick start](#quick-start) · [Data](#data) · [Record fields](#record-fields) ·
[Host your own copy](#host-your-own-copy) · [Corrections](#corrections)
</div>

> [!IMPORTANT]
> This list only helps you find programs. It is not a bug bounty program, so please do not send reports here. Send each finding directly to the company through its official page, and stay within its scope and rules.

## What's inside

- **Self-hosted only** — paid programs run by the company itself, not listings
  on a bounty platform.
- **Official sources** — every record links back to the company's own page.
- **Plain JSON** — download it, filter it with `jq`, mirror it, or build your
  own search on top.
- **No guessing** — if a company does not publish a detail, the record says
  `unknown` or `not-defined` instead of filling in a guess.

Current snapshot — Active programs: 181, visible active programs: 177, hidden community-reported programs: 4, full safe harbour: 80, generated

<!-- community-reported-hidden -->
> Community-reported safety note: 4 active entries are hidden from the visible list because they match community scam reports. They stay in the data with a specific reason, evidence link, and report date in [data/scam-flags.json](data/scam-flags.json); do not work on hidden entries.
`2026-12-26T16:51:55Z` (UTC) from source commit
`a2e09d880ab0677ff3d34154e066a62ca8890fc9`. Counts change as programs open and
close, so check [`data/manifest.json`](data/manifest.json) for the latest
numbers and checksum before quoting them.

<details>
<summary>List checksum (SHA-256)</summary>

```text
8a43aea054d668f69c3893e4699fe3ad34fe9e8d12da018043af56fc68e04ba9  data/programs.json
```

</details>

## Quick start

Download the list, then explore it with `jq`:

```bash
curl -fsSL https://raw.githubusercontent.com/itskeiko/selfhosted-bounty/main/data/programs.json -o programs.json

# How many programs are there?
jq '.programs | length' programs.json

# Active programs with a defined scope: company and official page
jq -r '.programs[] | select(.status == "active" and .scope == "defined")
  | "\(.company)\t\(.url)"' programs.json

# Find a company by name (replace "example")
jq '.programs[] | select(.company | test("example"; "i"))' programs.json
```

That's it. Before relying on an older copy, check
[`data/manifest.json`](data/manifest.json) for the latest counts and checksum.

## Data

| File | What's in it |
|---|---|
| [`data/programs.json`](data/programs.json) | The list: metadata plus the `programs` array |
| [`data/manifest.json`](data/manifest.json) | Generation time, current counts, SHA-256 of `programs.json` |
| [`data/source.json`](data/source.json) | Where the list came from |
| [`data/evidence.json`](data/evidence.json) | Evidence behind the records |
| [`docs/FIXES.md`](docs/FIXES.md) | Log of known fixes and corrections |

## Record fields

| Field | Meaning |
|---|---|
| `company` | Company running the program |
| `url` | Official program page. Start here before testing anything. |
| `contact` | Published reporting contact, when available |
| `program_type` | For example, `bounty` |
| `status` | For example, `active` |
| `scope` | `defined`, or `not-defined` when none is published |
| `identity_verification` | Published requirement, or `unknown` |
| `added_at_utc` / `first_seen_at` | The day it joined the hunt list |
| `last_checked` | When the official page was last checked |

Example record (trimmed):

```json
{
  "company": "Example Inc.",
  "url": "https://example.com/security/bounty",
  "contact": "security@example.com",
  "program_type": "bounty",
  "status": "active",
  "scope": "defined",
  "identity_verification": "unknown",
  "last_checked": "2026-12-25"
}
```

> [!WARNING]
> `unknown` and `not-defined` mean **not published** — not "allowed". Programs
> also change without notice, so re-read the official page, scope,
> safe-harbour terms and payout rules before every test. Being listed here is
> not a promise that a company will pay.

## Host your own copy

The list is a simple JSON file, so you can keep it anywhere you like. Clone the repo, serve the folder, and pull whenever you want the latest programs.

```bash
git clone https://github.com/itskeiko/selfhosted-bounty.git
cd selfhosted-bounty
python3 -m http.server 8000
# http://localhost:8000/data/programs.json
```

You are welcome to build your own search, alerts or exports on top — please
credit us when you share it. Each update refreshes `data/manifest.json`
(counts, generation time, checksum) and `data/source.json` (provenance), so
you can pin or verify an exact snapshot instead of trusting a copy of
unknown age.

## Corrections

Found a program that has closed, a scope that changed, or a self-hosted bounty
we missed? Open an issue with:

1. The company and the record `url`.
2. The **official page** that shows the change.
3. What should change: status, scope, contact, or another field.

Again, please do not send vulnerability reports here — those go to the company
directly.

## Support

Thank you so much for being here. Every program is carefully filtered and checked on official pages, so finding a target feels easier. If you choose to support this list, thank you from the heart. It truly helps keep it alive.

## Usage and licence

© 2026 selfhosted-bounty. This list helps hunters find paid bug bounty programs companies run themselves. Every program is carefully filtered and checked on official pages for rewards, scope, contact, safe harbour, and identity rules where published.

You may use it for personal, non-commercial research and share small excerpts with credit and a link back. Please ask first before commercial use, bulk scraping, mirroring, or publishing it as a competing list.

This is a helper list, not a bounty program. It does not accept vulnerability reports and does not give permission to test. Always read the official program page and stay within its scope and rules.

---

<div align="center">

<img src="docs/assets/footer-logo.png" alt="its-keiko logo" width="32"><br>
Spend less time searching, more time hunting your next target.<br>
<small>its-keiko</small>

</div>
