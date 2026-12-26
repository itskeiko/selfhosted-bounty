#!/usr/bin/env python3
"""Single source of truth for selfhosted-bounty.

Authoritative records are data/programs.json (active) and data/paused.json
(paused). safe_harbour is the only safe-harbour field. rewards text is the
published reward; payout_table, min_payout, max_payout and currency are its
numeric projection when that text parses to one amount. A positive
payout_table with null rewards keeps the numbers and leaves the text unknown.
Unknown stays null or "unknown", never 0. Counts are len(records).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DATASET_NAME = "selfhosted-bounty"
WEBSITE_SCHEMA = "selfhosted-bounty-website-data/1"
SOURCE_NOTICE = ("© 2026 selfhosted-bounty contributors (itskeiko/selfhosted-bounty). "
                 "Source: https://github.com/itskeiko/selfhosted-bounty. "
                 "Licensed under the selfhosted-bounty contributors Data License. Attribution required.")
FORBIDDEN_OLD_NAME = "keiko-" + "radar"
DATA = ROOT / "data"
CURRENCIES = (
    ("CAD", re.compile(r"\bCAD\b", re.I)),
    ("EUR", re.compile(r"€|\bEUR\b", re.I)),
    ("GBP", re.compile(r"£|\bGBP\b", re.I)),
    ("USD", re.compile(r"US\$|\bUSD\b|\$", re.I)),
)
SAFE_VALUES = ("full", "partial", "unknown")
COUNT_KEYS = ("active", "visible_active", "hidden_flagged", "paused", "total")


def load_json(path, default=None):
    if not path.exists():
        if default is not None:
            return default
        raise FileNotFoundError(path)
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def is_hidden(p):
    return (p.get("flag") or {}).get("visibility") == "hidden"


def host_of(url):
    return (urlparse(url or "").hostname or "").lower().removeprefix("www.")


def norm_name(value):
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def to_num(value):
    number = float(value)
    return int(number) if number.is_integer() else number


def empty_reward():
    return {"rewards": None, "payout_table": None, "min_payout": None, "max_payout": None, "currency": None}


def parse_reward_text(raw):
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return {"amount": to_num(raw), "currency": None, "raw": raw}
    text = str(raw).strip()
    if not text or text.lower() in {"unknown", "n/a", "na", "none", "not-defined", "-"}:
        return None
    currency = next((name for name, rx in CURRENCIES if rx.search(text)), None)
    nums = re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))
    if len(nums) != 1:
        return {"amount": None, "currency": currency, "raw": text, "unparsed": True}
    return {"amount": to_num(nums[0]), "currency": currency, "raw": text}


def min_max(table):
    if not table:
        return None, None
    eligible = [table[tier] for tier in table if tier != "informational"]
    return (min(eligible) if eligible else None), max(table.values())


def positive_tiers(table):
    if not isinstance(table, dict):
        return {}
    return {str(k): to_num(v) for k, v in table.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0}


def canonical_reward(p):
    """Projection rules. Does not invent a currency or a zero tier.

    payout_table holds the highest published figure per tier and wins when
    present. rewards text (often the lower end of a range) only fills the
    table when no numeric tier is stored.
    """
    rewards = p.get("rewards")
    table = p.get("payout_table")
    notes = []
    kept = positive_tiers(table)
    unconfirmed = p.get("max_status") == "unconfirmed"
    if kept or unconfirmed:
        currency = p.get("currency") if p.get("currency") in {"USD", "EUR", "GBP", "CAD"} else None
        out = {"rewards": rewards or None, "payout_table": kept or None, "currency": currency}
        out["min_payout"], out["max_payout"] = min_max(kept)
        if unconfirmed:
            out["max_payout"] = None
        return out, notes
    if isinstance(rewards, dict) and rewards:
        parsed = {}
        for tier, raw in rewards.items():
            one = parse_reward_text(raw)
            if not one or one.get("unparsed") or one.get("amount") is None:
                notes.append(f"{tier}: unparsed {raw!r} left unknown")
                continue
            parsed[str(tier)] = one
        if not parsed:
            notes.append("rewards text did not parse; numeric table cleared")
            return empty_reward(), notes
        currencies = {item["currency"] for item in parsed.values()}
        currency = next(iter(currencies)) if len(currencies) == 1 and None not in currencies else None
        if currency is None:
            notes.append(f"currency unknown ({sorted(currencies, key=lambda v: str(v))})")
        out = {
            "rewards": {tier: item["raw"] if isinstance(item["raw"], str) else str(item["amount"]) for tier, item in parsed.items()},
            "payout_table": {tier: item["amount"] for tier, item in parsed.items()},
            "currency": currency,
        }
        out["min_payout"], out["max_payout"] = min_max(out["payout_table"])
        if isinstance(table, dict):
            for tier, item in parsed.items():
                old = table.get(tier)
                if isinstance(old, (int, float)) and not isinstance(old, bool) and to_num(old) != item["amount"]:
                    notes.append(f"payout_table.{tier}: {old} replaced by rewards {item['raw']}")
            for tier, old in table.items():
                if tier not in parsed and not (isinstance(old, (int, float)) and not isinstance(old, bool) and float(old) == 0):
                    notes.append(f"payout_table.{tier} dropped; not in rewards text")
        return out, notes
    if isinstance(table, dict) and table:
        kept = {}
        for tier, raw in table.items():
            if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                notes.append(f"payout_table.{tier}: non-numeric {raw!r} dropped")
                continue
            if float(raw) == 0:
                notes.append(f"payout_table.{tier}: 0 is not evidence; left unknown")
                continue
            kept[str(tier)] = to_num(raw)
        if not kept:
            notes.append("payout_table had no published amount")
            return empty_reward(), notes
        currency = p.get("currency") if p.get("currency") in {"USD", "EUR", "GBP", "CAD"} else None
        if p.get("currency") not in (None, currency):
            notes.append(f"currency {p.get('currency')!r} is not a known code; left unknown")
        out = {"rewards": None, "payout_table": kept, "currency": currency}
        out["min_payout"], out["max_payout"] = min_max(kept)
        notes.append("rewards text unknown; kept non-zero payout_table")
        return out, notes
    if p.get("min_payout") not in (None, 0) or p.get("max_payout") not in (None, 0):
        notes.append("min/max cleared; no reward table")
    return empty_reward(), notes


def canonical_safe(p):
    has_br = "safe_harbour" in p
    has_am = "safe_harbor" in p
    british = p.get("safe_harbour") if has_br else None
    american = p.get("safe_harbor") if has_am else None
    if has_br and has_am and british != american:
        return "unknown", f"conflict safe_harbour={british!r} safe_harbor={american!r}; left unknown"
    value = british if has_br else american if has_am else "unknown"
    if value in (None, ""):
        value = "unknown"
    if value not in SAFE_VALUES:
        return "unknown", f"invalid safe harbour {value!r}; left unknown"
    if has_am and not has_br:
        return value, f"safe_harbor={value!r} moved to safe_harbour"
    if has_am and has_br:
        return value, "dropped duplicate safe_harbor"
    if not has_br:
        return "unknown", "missing safe harbour; left unknown"
    return value, ""


def normalize_record(p):
    changes = []
    before_safe = {"safe_harbour": p.get("safe_harbour") if "safe_harbour" in p else None, "safe_harbor": p.get("safe_harbor") if "safe_harbor" in p else None}
    safe, safe_note = canonical_safe(p)
    p.pop("safe_harbor", None)
    if "source_notice" in p:
        p["source_notice"] = SOURCE_NOTICE
    if p.get("safe_harbour") != safe or "safe_harbour" not in p or before_safe["safe_harbor"] is not None:
        if before_safe != {"safe_harbour": safe, "safe_harbor": None}:
            changes.append({"field": "safe_harbour", "before": before_safe, "after": safe, "reason": safe_note or "canonical safe_harbour"})
    p["safe_harbour"] = safe
    before_reward = {key: p.get(key) if key in p else None for key in ("rewards", "payout_table", "min_payout", "max_payout", "currency")}
    reward, notes = canonical_reward(p)
    if before_reward != reward:
        changes.append({"field": "rewards", "before": before_reward, "after": reward, "reason": "; ".join(notes) or "aligned to rewards"})
    p.update(reward)
    flag = p.get("flag") or {}
    if flag.get("visibility") == "hidden":
        p["hidden"] = True
        p["visibility"] = "hidden"
    elif p.get("hidden") is False:
        p.pop("hidden", None)
        changes.append({"field": "hidden", "before": False, "after": None, "reason": "false hidden is not a second visibility field"})
    if p.get("visibility") == "visible":
        p.pop("visibility", None)
    return changes


def published_tiers(p):
    table = p.get("payout_table")
    if isinstance(table, dict):
        tiers = [key for key, value in table.items() if isinstance(value, (int, float)) and not isinstance(value, bool)]
        if tiers:
            return tiers
    rewards = p.get("rewards")
    if isinstance(rewards, dict):
        return [key for key, value in rewards.items() if value not in (None, "")]
    if isinstance(rewards, list):
        return [value for value in rewards if value not in (None, "")]
    return []


def score_program(p):
    tiers = published_tiers(p)
    reward = 40 if tiers else 0
    harbour = {"full": 25, "partial": 10}.get(p.get("safe_harbour"), 0)
    contact = 15 if p.get("contact") or p.get("contact_email") else 0
    active = 10 if p.get("status", "active") == "active" else 0
    depth = min(10, len(tiers) * 2)
    return {
        "company": p.get("company"),
        "url": p.get("url"),
        "score": reward + harbour + contact + active + depth,
        "parts": {"reward": reward, "safe_harbour": harbour, "contact": contact, "active": active, "table_depth": depth},
    }


def has_table(p):
    table = p.get("payout_table")
    return isinstance(table, dict) and any(isinstance(value, (int, float)) and not isinstance(value, bool) for value in table.values())


def safe_tally(rows):
    counts = Counter(p.get("safe_harbour") for p in rows)
    return {name: counts.get(name, 0) for name in SAFE_VALUES}


def reward_summary(rows):
    currencies = Counter()
    with_table = with_range = 0
    maximum = None
    for row in rows:
        if has_table(row):
            with_table += 1
            currencies[row.get("currency") or "unknown"] += 1
        if row.get("min_payout") is not None and row.get("max_payout") is not None:
            with_range += 1
        if isinstance(row.get("max_payout"), (int, float)) and not isinstance(row.get("max_payout"), bool):
            maximum = row["max_payout"] if maximum is None else max(maximum, row["max_payout"])
    total = {}
    for row in rows:
        if row.get("max_payout") is not None:
            key = row.get("currency") or "unknown"
            total[key] = total.get(key, 0) + row["max_payout"]
    return {
        "total_max_payout": sum(total.values()),
        "total_by_currency": dict(sorted(total.items())),
        "with_table": with_table,
        "unknown": len(rows) - with_table,
        "with_range": with_range,
        "max_payout": maximum,
        "by_currency": {key: value for key, value in (("USD", currencies.get("USD", 0)), ("EUR", currencies.get("EUR", 0)), ("GBP", currencies.get("GBP", 0)), ("CAD", currencies.get("CAD", 0)), ("unknown", currencies.get("unknown", 0))) if value},
    }


def fresh_key(p):
    return str(p.get("added_at_utc") or p.get("first_seen_at") or p.get("first_seen") or "")


def build_facts(programs, paused):
    hidden = [p for p in programs if is_hidden(p)]
    visible = [p for p in programs if not is_hidden(p)]
    counts = {
        "active": sum(1 for p in programs if p.get("status") == "active"),
        "visible_active": len(visible),
        "hidden_flagged": len(hidden),
        "paused": sum(1 for p in paused if p.get("status") == "paused"),
        "total": len(programs) + len(paused),
    }
    scores = sorted((score_program(p) for p in visible), key=lambda item: (-item["score"], (item["company"] or "").lower()))
    average = round(sum(item["score"] for item in scores) / len(scores), 2) if scores else None
    fresh = sorted(visible, key=lambda p: (fresh_key(p), (p.get("company") or "").lower()), reverse=True)
    return {
        "counts": counts,
        "safe_harbour": safe_tally(programs),
        "safe_harbour_visible": safe_tally(visible),
        "safe_harbour_hidden": safe_tally(hidden),
        "safe_harbour_paused": safe_tally(paused),
        "rewards": reward_summary(programs),
        "average_score": average,
        "scores": scores,
        "fresh": fresh,
        "visible": visible,
        "hidden": hidden,
    }


def stats_document(facts):
    counts, safe, rewards = facts["counts"], facts["safe_harbour"], facts["rewards"]
    return {
        "generated_at": facts["generated_on"],
        "counts": counts,
        "safe_harbour": safe,
        "safe_harbour_visible": facts["safe_harbour_visible"],
        "rewards": rewards,
        "average_score": facts["average_score"],
        "active_entries": counts["active"],
        "visible_active": counts["visible_active"],
        "hidden_flagged": counts["hidden_flagged"],
        "paused": counts["paused"],
        "full_safe_harbour": safe["full"],
        "safe_harbour_unknown": safe["unknown"],
        "with_reward_table": rewards["with_table"],
    }


def manifest_document(facts):
    counts, safe = facts["counts"], facts["safe_harbour"]
    return {
        "name": DATASET_NAME,
        "generated_at_utc": facts["generated_at_utc"],
        "programs_sha256": facts["programs_sha256"],
        "paused_sha256": facts["paused_sha256"],
        "counts": counts,
        "safe_harbour": safe,
        "rewards": facts["rewards"],
        "average_score": facts["average_score"],
        "active": counts["active"],
        "visible_active": counts["visible_active"],
        "hidden_flagged": counts["hidden_flagged"],
        "paused": counts["paused"],
        "total": counts["total"],
        "full_safe_harbor": safe["full"],
        "paused_file": "data/paused.json",
    }


def audit_document(facts, programs, paused):
    errors = []
    seen = {}
    for label, rows in (("data/programs.json", programs), ("data/paused.json", paused)):
        for index, row in enumerate(rows):
            key = (norm_name(row.get("company")), host_of(row.get("url")))
            if key in seen:
                errors.append(f"{label}[{index}].company: duplicate of {seen[key]}")
            else:
                seen[key] = f"{label}[{index}] {row.get('company')}"
            url = row.get("url") or ""
            if url and not url.startswith("https://"):
                errors.append(f"{label}[{index}].url: non-https {url}")
    for index, row in enumerate(programs):
        if is_hidden(row):
            flag = row.get("flag") or {}
            if not (flag.get("reason") and flag.get("evidence_url") and flag.get("report_date")):
                errors.append(f"data/programs.json[{index}].flag: hidden entry missing reason, evidence_url, or report_date")
    doc = stats_document(facts)
    doc.update({
        "missing_last_checked": sum(1 for row in programs if not row.get("last_checked")),
        "empty_reward_table": facts["rewards"]["unknown"],
        "guardianx": {
            "active": any(norm_name(row.get("company")) == "guardianx" for row in programs),
            "paused": any(norm_name(row.get("company")) == "guardianx" for row in paused),
            "flagged": any(norm_name(row.get("company")) == "guardianx" for row in load_json(DATA / "scam-flags.json", {}).get("flagged", [])) if (DATA / "scam-flags.json").exists() else False,
        },
        "errors": errors,
    })
    return doc


def website_document(facts, programs, paused):
    def prep(rows, status):
        out = []
        for row in rows:
            item = dict(row)
            item["status"] = status
            item["visibility"] = "paused" if status == "paused" else ("hidden" if is_hidden(row) else "visible")
            out.append(item)
        return sorted(out, key=lambda row: (fresh_key(row), str(row.get("company", "")).lower()), reverse=True)

    rewards = facts["rewards"]
    return {
        "name": DATASET_NAME,
        "schema": WEBSITE_SCHEMA,
        "generated_at_utc": facts["generated_at_utc"],
        "programs_sha256": facts["programs_sha256"],
        "counts": facts["counts"],
        "full_safe_harbor": facts["safe_harbour"]["full"],
        "safe_harbour": facts["safe_harbour"],
        "reward": {
            "with_table": rewards["with_table"],
            "empty_table": rewards["unknown"],
            "with_range": rewards["with_range"],
            "max_payout": rewards["max_payout"],
            "by_currency": rewards["by_currency"],
        },
        "programs": prep(programs, "active") + prep(paused, "paused"),
    }


def scores_document(facts):
    return {
        "generated_at": facts["generated_on"],
        "formula": {"reward": 40, "safe_harbour_full": 25, "safe_harbour_partial": 10, "safe_harbour_unknown": 0, "contact": 15, "active": 10, "table_depth": 10, "reward_if_unknown": 0},
        "counts": facts["counts"],
        "safe_harbour": facts["safe_harbour"],
        "rewards": facts["rewards"],
        "average_score": facts["average_score"],
        "programs": facts["scores"],
    }


def records_document(facts):
    rows = []
    for row in facts["visible"]:
        scope = row.get("scope") if row.get("scope") in {"defined", "not-defined", "unknown"} else "unknown"
        rows.append({
            "company": row.get("company"),
            "url": row.get("url"),
            "first_seen_at": row.get("first_seen_at"),
            "last_checked": row.get("last_checked"),
            "safe_harbour": row.get("safe_harbour"),
            "scope": scope,
            "scope_status": scope,
        })
    return rows


def picks_document(facts):
    scores = facts["scores"]
    stamp = facts["generated_on"]
    index = int(hashlib.sha256(stamp.encode()).hexdigest(), 16) % max(1, len(scores))
    week = int(stamp.replace("-", "")) % max(1, len(scores)) if scores else 0
    fresh = [{
        "company": row.get("company"),
        "url": row.get("url"),
        "added_at_utc": row.get("added_at_utc"),
        "first_seen_at": row.get("first_seen_at"),
        "safe_harbour": row.get("safe_harbour"),
        "currency": row.get("currency"),
        "max_payout": row.get("max_payout"),
    } for row in facts["fresh"][:10]]
    return {
        "generated_at": stamp,
        "daily_pick": scores[index] if scores else None,
        "program_of_the_week": scores[week] if scores else None,
        "hall_of_fame": scores[:10],
        "top_programs": scores[:25],
        "fresh_finds": fresh,
        "categories": dict(Counter(row.get("program_type") or "unknown" for row in facts["visible"])),
        "safe_harbour_categories": facts["safe_harbour_visible"],
        "quality_dashboard": stats_document(facts),
    }


def filters_document(facts):
    return {
        "generated_at": facts["generated_on"],
        "full_safe_harbour": [row.get("company") for row in facts["visible"] if row.get("safe_harbour") == "full"],
        "with_reward_table": [row.get("company") for row in facts["visible"] if has_table(row)],
        "top_scored": [row["company"] for row in facts["scores"][:25]],
    }


def sync_document(facts):
    counts = facts["counts"]
    return {
        "generated_at": facts["generated_on"],
        "counts": counts,
        "safe_harbour": facts["safe_harbour"],
        "rewards": facts["rewards"],
        "average_score": facts["average_score"],
        "readme_badge": f"{counts['visible_active']} visible of {counts['active']} active entries",
    }


def health_document(facts, audit):
    return {
        "generated_at": facts["generated_on"],
        "ok": not audit["errors"],
        "counts": facts["counts"],
        "visible_active": facts["counts"]["visible_active"],
        "hidden_flagged": facts["counts"]["hidden_flagged"],
    }


def source_document(facts, current):
    doc = dict(current or {})
    doc.update({
        "programs_sha256": facts["programs_sha256"],
        "active": facts["counts"]["active"],
        "full_safe_harbor": facts["safe_harbour"]["full"],
        "visible_active": facts["counts"]["visible_active"],
        "hidden_flagged": facts["counts"]["hidden_flagged"],
        "paused": facts["counts"]["paused"],
        "total": facts["counts"]["total"],
    })
    return doc


def money(value, currency):
    symbol = {"USD": "$", "EUR": "\u20ac", "GBP": "\u00a3"}.get(currency)
    if symbol:
        return f"{symbol}{value:,}"
    return f"{value:,} {currency or '(currency unknown)'}"


def reward_label(row):
    if row.get("max_payout") is not None:
        return money(row["max_payout"], row.get("currency"))
    return "Discretionary" if row.get("reward_type") == "discretionary" else "Unknown"


def render_readme(root, facts):
    counts = facts["counts"]
    safe = facts["safe_harbour"]
    visible_safe = facts["safe_harbour_visible"]
    rewards = facts["rewards"]
    active = counts["active"]
    visible = counts["visible_active"]
    hidden = counts["hidden_flagged"]
    paused = counts["paused"]
    currencies = ", ".join(f"{name} {amount}" for name, amount in rewards["by_currency"].items()) or "none published"
    top = max((row for row in facts["visible"] if row.get("max_payout") is not None), key=lambda row: row["max_payout"], default=None)
    maximum = money(top["max_payout"], top.get("currency")) if top else "Unknown"
    total = f"${rewards['total_max_payout']:,}"
    unconfirmed = ", ".join(row["company"] for row in facts["visible"] + facts["hidden"] if row.get("max_status") == "unconfirmed") or "none"
    mix = ", ".join(money(amount, name) for name, amount in rewards["total_by_currency"].items())
    average = facts["average_score"] if facts["average_score"] is not None else "unknown"
    fresh_rows = "\n".join(
        f"| {index} | {row.get('company')} | {reward_label(row)} | {row.get('safe_harbour')} | {row.get('url')} |"
        for index, row in enumerate(facts["fresh"][:5], 1)
    )
    top_rows = "\n".join(
        f"| {index} | {row['company']} | {row['score']} | {row['parts']['reward']} | {row['parts']['safe_harbour']} | {row['parts']['table_depth']} |"
        for index, row in enumerate(facts["scores"][:5], 1)
    )
    licence = (root / "LICENSE").read_text(encoding="utf-8").strip() if (root / "LICENSE").exists() else "unknown"
    return f"""<img src="docs/assets/hero.svg" alt="selfhosted-bounty" width="880">

<table>
<tr>
<td width="190" valign="top"><img src="docs/assets/logo.png" alt="its-keiko logo" width="170" height="170"></td>
<td valign="center"><h1>Find a paid program</h1><img alt="Paid, self-hosted bug bounty programs, checked against official company pages, read the scope before testing" src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=19&duration=3200&pause=1100&color=7d8a99&center=false&vCenter=true&width=760&height=36&lines=Paid%2C+self-hosted+bug+bounty+programs;Checked+against+official+company+pages;Read+the+scope+before+testing"></td>
</tr>
</table>

[![Active programs](https://img.shields.io/badge/active%20programs-{active}-3f5f5b)](data/manifest.json)
[![Visible active programs](https://img.shields.io/badge/visible%20active%20programs-{visible}-6f8a77?style=flat-square)](data/scam-flags.json)
[![Full safe harbour](https://img.shields.io/badge/full%20safe%20harbour-{safe['full']}-475569)](data/manifest.json)

<p align="center"><a href="#snapshot">Snapshot</a> · <a href="#rewards">Rewards</a> · <a href="#fresh-5">Fresh 5</a> · <a href="#how-we-check">How we check</a> · <a href="#program-score">Program Score</a> · <a href="#quick-start">Quick start</a> · <a href="#data-files">Data files</a> · <a href="#record-fields">Record fields</a> · <a href="#host">Host</a> · <a href="#corrections">Corrections</a> · <a href="#support">Support</a> · <a href="#licence">Licence</a></p>


> [!IMPORTANT]
> This list only helps you find programs. It is not a bug bounty program, so please do not send reports here. Send each finding directly to the company through its official page, and stay within its scope and rules.

## Snapshot

Active programs: {active}, visible active programs: {visible}, hidden community-reported programs: {hidden}, full safe harbour: {safe['full']}.

Generated `{facts['generated_at_utc']}` from [`data/programs.json`](data/programs.json) and [`data/paused.json`](data/paused.json). The figures below are a projection, not a second copy.

| Population | Programs | Full safe harbour | Partial | Unknown |
|---|---:|---:|---:|---:|
| Active programs | {active} | {safe['full']} | {safe['partial']} | {safe['unknown']} |
| Visible active programs | {visible} | {visible_safe['full']} | {visible_safe['partial']} | {visible_safe['unknown']} |
| Hidden community-reported programs | {hidden} | {facts['safe_harbour_hidden']['full']} | {facts['safe_harbour_hidden']['partial']} | {facts['safe_harbour_hidden']['unknown']} |
| Paused programs | {paused} | {facts['safe_harbour_paused']['full']} | {facts['safe_harbour_paused']['partial']} | {facts['safe_harbour_paused']['unknown']} |
| Total records | {counts['total']} | | | |

<!-- community-reported-hidden -->
> Community-reported safety note: {hidden} active entries are hidden from the visible list because they match community scam reports. They stay in the data with a specific reason, evidence link, and report date in [data/scam-flags.json](data/scam-flags.json); do not work on hidden entries.

[`data/manifest.json`](data/manifest.json) checksum `{facts['programs_sha256']}` for `data/programs.json`.

## Rewards

A published table is a set of tiers with amounts. Unknown means the program did not publish a figure we could store. It is not zero and it is not "no reward".

| | Active programs |
|---|---:|
| Published reward table | {rewards['with_table']} |
| Reward unknown | {rewards['unknown']} |
| Min and max both known | {rewards['with_range']} |
| Highest known max | {maximum} |
| Total active | {total} |

Currencies, as published, with no conversion: {currencies}.

Definitions, computed from active records (hidden ones included):

- **Published reward table**: at least one tier above zero in `payout_table`. Every other active record counts as reward unknown.
- **Highest known max**: largest `max_payout` among visible records.
- **Total active**: sum of each record's `max_payout`. Records marked `max_status: unconfirmed` ({unconfirmed}) add nothing. It adds different currencies at face value ({mix}), so it is an indicator, not a dollar amount or a prize pool.
- **Full safe harbour**: records whose `safe_harbour` is `full`.

## Fresh 5

Newest visible programs by `added_at_utc`.

| | Company | Max reward | Safe harbour | Official page |
|---|---|---|---|---|
{fresh_rows}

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

Visible programs scored: {len(facts['scores'])}. Average score: {average}.

| | Company | Score | Reward | Safe harbour | Depth |
|---|---|---:|---:|---:|---:|
{top_rows}

## Quick start

`data/programs.json` is a JSON array.

```bash
curl -fsSL https://raw.githubusercontent.com/itskeiko/selfhosted-bounty/main/data/programs.json -o programs.json

# How many programs are in this file?
jq 'length' programs.json

# Active programs with a defined scope
jq -r '.[] | select(.status == "active" and .scope == "defined") | "\\(.company)\\t\\(.url)"' programs.json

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

{licence}

<div align="center">

<img src="docs/assets/footer-logo.png" alt="" width="32"><br>
<small>Spend less time searching, more time hunting your next target.</small><br>
<small>its-keiko</small>

</div>
"""


def source_errors(rows, path, expected_status):
    errors = []
    for index, row in enumerate(rows):
        loc = f"{path}[{index}]"
        if "safe_harbor" in row:
            errors.append(f"{loc}.safe_harbor: duplicate field {row.get('safe_harbor')!r}; authoritative field is safe_harbour ({row.get('safe_harbour')!r})")
        if row.get("safe_harbour") not in SAFE_VALUES:
            errors.append(f"{loc}.safe_harbour: {row.get('safe_harbour')!r} is not full, partial, or unknown")
        if row.get("status") != expected_status:
            errors.append(f"{loc}.status: stored {row.get('status')!r} != {expected_status}")
        reward, _notes = canonical_reward(row)
        for field, expected in reward.items():
            if row.get(field) != expected:
                errors.append(f"{loc}.{field}: stored {row.get(field)!r} != canonical {expected!r}")
        flag_vis = (row.get("flag") or {}).get("visibility")
        if flag_vis == "hidden":
            if row.get("hidden") is not True:
                errors.append(f"{loc}.hidden: stored {row.get('hidden')!r} != true required by flag.visibility")
            if row.get("visibility") != "hidden":
                errors.append(f"{loc}.visibility: stored {row.get('visibility')!r} != hidden")
        elif row.get("hidden") is True or row.get("visibility") == "hidden":
            errors.append(f"{loc}.hidden: hidden/visibility disagrees with flag.visibility")
    return errors


def diff_field(errors, path, field, stored, expected):
    if stored != expected:
        errors.append(f"{path} {field}: stored {stored!r} != computed {expected!r}")


def projection_errors(root, facts, programs, paused):
    data = root / "data"
    errors = []
    readme_text = (root / "README.md").read_text(encoding="utf-8")
    if 'alt="selfhosted-bounty"' not in readme_text or FORBIDDEN_OLD_NAME in readme_text:
        errors.append("README name must be selfhosted-bounty")
    for data_file in sorted(data.glob("*.json")):
        if FORBIDDEN_OLD_NAME in data_file.read_text(encoding="utf-8"):
            errors.append(f"{data_file.name}: forbidden old dataset name present")
    manifest = load_json(data / "manifest.json", None)
    if not isinstance(manifest, dict):
        errors.append("data/manifest.json: missing")
        return errors
    expected_manifest = manifest_document(facts)
    for field, expected in expected_manifest.items():
        diff_field(errors, "data/manifest.json", field, manifest.get(field), expected)
    if facts["safe_harbour"]["full"] != manifest.get("full_safe_harbor"):
        errors.append("data/manifest.json full_safe_harbor: alias disagrees with safe_harbour.full")
    stats = load_json(data / "stats.json", None)
    expected_stats = stats_document(facts)
    if stats != expected_stats:
        diff_field(errors, "data/stats.json", "document", stats, expected_stats)
    for alias, key, source in (
        ("active_entries", "active", facts["counts"]),
        ("visible_active", "visible_active", facts["counts"]),
        ("hidden_flagged", "hidden_flagged", facts["counts"]),
        ("paused", "paused", facts["counts"]),
        ("full_safe_harbour", "full", facts["safe_harbour"]),
        ("safe_harbour_unknown", "unknown", facts["safe_harbour"]),
        ("with_reward_table", "with_table", facts["rewards"]),
    ):
        if isinstance(stats, dict) and stats.get(alias) != source[key]:
            errors.append(f"data/stats.json {alias}: stored {stats.get(alias)!r} != computed {source[key]!r}")
    audit = audit_document(facts, programs, paused)
    stored_audit = load_json(data / "audit-report.json", None)
    if stored_audit != audit:
        diff_field(errors, "data/audit-report.json", "document", stored_audit, audit)
    if audit["errors"]:
        errors.extend(f"data/audit-report.json errors: {item}" for item in audit["errors"])
    if audit["empty_reward_table"] != facts["rewards"]["unknown"]:
        errors.append("data/audit-report.json empty_reward_table: disagrees with rewards.unknown")
    website = load_json(data / "website.json", None)
    expected_website = website_document(facts, programs, paused)
    if website != expected_website:
        if not isinstance(website, dict):
            errors.append("data/website.json: missing or not an object")
        else:
            for field in ("name", "schema", "generated_at_utc", "programs_sha256", "counts", "full_safe_harbor", "safe_harbour", "reward"):
                diff_field(errors, "data/website.json", field, website.get(field), expected_website[field])
            if website.get("full_safe_harbor") != facts["safe_harbour"]["full"]:
                errors.append("data/website.json full_safe_harbor: alias disagrees with safe_harbour.full")
            if (website.get("reward") or {}).get("empty_table") != facts["rewards"]["unknown"]:
                errors.append("data/website.json reward.empty_table: disagrees with rewards.unknown")
            if len(website.get("programs") or []) != len(expected_website["programs"]):
                errors.append(f"data/website.json programs: stored length {len(website.get('programs') or [])} != computed {len(expected_website['programs'])}")
    scores = load_json(data / "scores.json", None)
    expected_scores = scores_document(facts)
    if scores != expected_scores:
        diff_field(errors, "data/scores.json", "counts", (scores or {}).get("counts") if isinstance(scores, dict) else None, facts["counts"])
        diff_field(errors, "data/scores.json", "average_score", (scores or {}).get("average_score") if isinstance(scores, dict) else None, facts["average_score"])
        diff_field(errors, "data/scores.json", "safe_harbour", (scores or {}).get("safe_harbour") if isinstance(scores, dict) else None, facts["safe_harbour"])
        if isinstance(scores, dict) and scores.get("programs") != expected_scores["programs"]:
            errors.append("data/scores.json programs: score projection disagrees")
    readme_path = root / "README.md"
    expected_readme = render_readme(root, facts)
    stored_readme = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""
    if stored_readme != expected_readme:
        errors.append("README.md body: stored text != projection from programs.json and paused.json")
        for label, needle in (
            ("active", f"Active programs: {facts['counts']['active']}"),
            ("full safe harbour", f"full safe harbour: {facts['safe_harbour']['full']}"),
            ("reward unknown", f"Reward unknown | {facts['rewards']['unknown']}"),
        ):
            if needle not in stored_readme:
                errors.append(f"README.md {label}: missing {needle!r}")
    expected_records = records_document(facts)
    if load_json(data / "records.json", None) != expected_records:
        errors.append("data/records.json document: stored != projection (safe_harbour and scope_status must follow the active records)")
    if load_json(data / "picks.json", None) != picks_document(facts):
        errors.append("data/picks.json document: stored != projection")
    if load_json(data / "filters.json", None) != filters_document(facts):
        errors.append("data/filters.json document: stored != projection")
    if load_json(data / "sync.json", None) != sync_document(facts):
        errors.append("data/sync.json document: stored != projection")
    health = health_document(facts, audit)
    if load_json(data / "health.json", None) != health:
        errors.append("data/health.json document: stored != projection")
    source = load_json(data / "source.json", None)
    if not isinstance(source, dict):
        errors.append("data/source.json: missing")
    else:
        for field, expected in {
            "programs_sha256": facts["programs_sha256"],
            "active": facts["counts"]["active"],
            "full_safe_harbor": facts["safe_harbour"]["full"],
            "visible_active": facts["counts"]["visible_active"],
            "hidden_flagged": facts["counts"]["hidden_flagged"],
            "paused": facts["counts"]["paused"],
            "total": facts["counts"]["total"],
        }.items():
            diff_field(errors, "data/source.json", field, source.get(field), expected)
    growth = load_json(data / "growth-history.json", [])
    if not growth or growth[-1] != expected_stats:
        errors.append("data/growth-history.json latest: stored != stats projection for the same generated_at")
    reward_hist = load_json(data / "reward-history.json", [])
    expected_reward_hist = {"generated_at": facts["generated_on"], "with_reward_table": facts["rewards"]["with_table"], "unknown": facts["rewards"]["unknown"], "average_score": facts["average_score"]}
    if not reward_hist or reward_hist[-1] != expected_reward_hist:
        errors.append("data/reward-history.json latest: stored != rewards projection")
    flags = load_json(data / "scam-flags.json", None) if (data / "scam-flags.json").exists() else None
    if isinstance(flags, dict):
        for field, expected in (
            ("active_entries", facts["counts"]["active"]),
            ("visible_active", facts["counts"]["visible_active"]),
            ("hidden_flagged", facts["counts"]["hidden_flagged"]),
            ("paused_entries", facts["counts"]["paused"]),
        ):
            diff_field(errors, "data/scam-flags.json", field, flags.get(field), expected)
    backup = load_json(data / "backup.json", None)
    expected_backup = {"generated_at": facts["generated_on"], "files": {path.name: sha256(path) for path in sorted(data.glob("*.json")) if path.name != "backup.json"}}
    if backup != expected_backup:
        errors.append("data/backup.json files: stored hashes != current data files")
    counted = facts["safe_harbour"]["full"] + facts["safe_harbour"]["partial"] + facts["safe_harbour"]["unknown"]
    if counted != len(programs):
        errors.append(f"data/programs.json safe_harbour: tally {counted} != record count {len(programs)}")
    if facts["counts"]["active"] != len(programs):
        errors.append(f"data/programs.json status: active count {facts['counts']['active']} != file length {len(programs)}")
    if facts["counts"]["paused"] != len(paused):
        errors.append(f"data/paused.json status: paused count {facts['counts']['paused']} != file length {len(paused)}")
    return errors


def attach_hashes(root, facts):
    data = root / "data"
    facts["programs_sha256"] = sha256(data / "programs.json")
    facts["paused_sha256"] = sha256(data / "paused.json")
    manifest = load_json(data / "manifest.json", {})
    facts["generated_at_utc"] = manifest.get("generated_at_utc")
    facts["generated_on"] = str(facts["generated_at_utc"] or "")[:10]
    return facts


def generate(root=ROOT, report_out=None, now=None):
    root = Path(root)
    data = root / "data"
    programs = load_json(data / "programs.json")
    paused = load_json(data / "paused.json")
    if not isinstance(programs, list) or not isinstance(paused, list):
        raise SystemExit("data/programs.json and data/paused.json must be arrays")
    report = []
    for path, rows in (("data/programs.json", programs), ("data/paused.json", paused)):
        for index, row in enumerate(rows):
            for change in normalize_record(row):
                report.append({"file": path, "index": index, "company": row.get("company"), **change})
    write_json(data / "programs.json", programs)
    write_json(data / "paused.json", paused)
    stamp = (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    facts = build_facts(programs, paused)
    facts["programs_sha256"] = sha256(data / "programs.json")
    facts["paused_sha256"] = sha256(data / "paused.json")
    facts["generated_at_utc"] = stamp
    facts["generated_on"] = stamp[:10]
    audit = audit_document(facts, programs, paused)
    write_json(data / "manifest.json", manifest_document(facts))
    write_json(data / "stats.json", stats_document(facts))
    write_json(data / "audit-report.json", audit)
    write_json(data / "scores.json", scores_document(facts))
    write_json(data / "website.json", website_document(facts, programs, paused))
    write_json(data / "records.json", records_document(facts))
    write_json(data / "picks.json", picks_document(facts))
    write_json(data / "filters.json", filters_document(facts))
    write_json(data / "sync.json", sync_document(facts))
    write_json(data / "health.json", health_document(facts, audit))
    write_json(data / "source.json", source_document(facts, load_json(data / "source.json", {})))
    growth_path = data / "growth-history.json"
    growth = load_json(growth_path, [])
    stats = stats_document(facts)
    if growth and growth[-1].get("generated_at") == facts["generated_on"]:
        growth[-1] = stats
    else:
        growth.append(stats)
    write_json(growth_path, growth)
    reward_path = data / "reward-history.json"
    reward_hist = load_json(reward_path, [])
    reward_entry = {"generated_at": facts["generated_on"], "with_reward_table": facts["rewards"]["with_table"], "unknown": facts["rewards"]["unknown"], "average_score": facts["average_score"]}
    if reward_hist and reward_hist[-1].get("generated_at") == facts["generated_on"]:
        reward_hist[-1] = reward_entry
    else:
        reward_hist.append(reward_entry)
    write_json(reward_path, reward_hist)
    (root / "README.md").write_text(render_readme(root, facts), encoding="utf-8")
    write_json(data / "backup.json", {"generated_at": facts["generated_on"], "files": {path.name: sha256(path) for path in sorted(data.glob("*.json")) if path.name != "backup.json"}})
    if report_out:
        Path(report_out).write_text(json.dumps({"changes": report, "counts": facts["counts"], "safe_harbour": facts["safe_harbour"], "safe_harbour_visible": facts["safe_harbour_visible"], "rewards": facts["rewards"], "average_score": facts["average_score"]}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"counts": facts["counts"], "safe_harbour": facts["safe_harbour"], "rewards": facts["rewards"], "average_score": facts["average_score"], "changes": len(report)}, indent=2))
    return 1 if audit["errors"] else 0


def validate(root=ROOT):
    root = Path(root)
    data = root / "data"
    programs = load_json(data / "programs.json")
    paused = load_json(data / "paused.json")
    errors = source_errors(programs, "data/programs.json", "active")
    errors += source_errors(paused, "data/paused.json", "paused")
    facts = build_facts(programs, paused)
    facts = attach_hashes(root, facts)
    errors.extend(projection_errors(root, facts, programs, paused))
    if errors:
        print(f"validation failed ({len(errors)})")
        for item in errors[:80]:
            print(f"- {item}")
        if len(errors) > 80:
            print(f"- ... {len(errors) - 80} more")
        return 1
    print(f"validation ok: {facts['counts']}")
    return 0


def self_test():
    failures = []
    duplicate = {"company": "A", "status": "active", "safe_harbour": "full", "safe_harbor": "partial", "rewards": {"critical": "$100"}, "payout_table": {"critical": 100}, "min_payout": 100, "max_payout": 100, "currency": "USD"}
    errs = source_errors([duplicate], "data/programs.json", "active")
    if not any("data/programs.json[0].safe_harbor" in item for item in errs):
        failures.append("duplicate safe_harbor was accepted")
    mismatch = {"company": "B", "status": "active", "safe_harbour": "unknown", "rewards": {"critical": "$100"}, "payout_table": {"critical": 250}, "min_payout": 100, "max_payout": 100, "currency": "USD"}
    errs = source_errors([mismatch], "data/programs.json", "active")
    if not any("data/programs.json[0].max_payout" in item and "canonical" in item for item in errs):
        failures.append(f"reward mismatch was accepted: {errs}")
    zeros = {"company": "C", "status": "active", "safe_harbour": "unknown", "rewards": None, "payout_table": {"critical": 0, "low": 0}, "min_payout": 0, "max_payout": 0, "currency": None}
    errs = source_errors([zeros], "data/programs.json", "active")
    if not any("data/programs.json[0].payout_table" in item for item in errs):
        failures.append("zero placeholder was accepted")
    active_row = {"company": "D", "status": "paused", "safe_harbour": "unknown", "rewards": None, "payout_table": None, "min_payout": None, "max_payout": None, "currency": None}
    errs = source_errors([active_row], "data/programs.json", "active")
    if not any("data/programs.json[0].status" in item for item in errs):
        failures.append("active count status mismatch was accepted")
    if failures:
        print("self-test FAILED")
        for item in failures:
            print(f"- {item}")
        return 1
    print("self-test ok")
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", nargs="?", choices=("generate", "validate"), default="validate")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--report-out")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()
    if args.self_test and self_test():
        raise SystemExit(1)
    if args.command == "generate":
        raise SystemExit(generate(Path(args.root), args.report_out))
    raise SystemExit(validate(Path(args.root)))


if __name__ == "__main__":
    main()
