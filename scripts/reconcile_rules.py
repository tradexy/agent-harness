#!/usr/bin/env python3
"""Reconcile rules for AI coding agents.

A coding agent working in a large repo reads rules from several places:
a team CLAUDE.md, per-developer guidance, team memory, individual memory,
and repo-level checks. Over time these drift, duplicate and contradict each
other. Contradictions cost tokens and produce failing output, because the
model is asked to satisfy two incompatible instructions.

This script collects every rule, then reports duplicates and likely
contradictions. It exits non-zero so CI fails when the rule set drifts.

Usage:
    python scripts/reconcile_rules.py [ROOT] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

RULE_FILES = ("CLAUDE.md", "AGENTS.md")
MEMORY_DIRS = (".claude", ".agent")

# Words that carry no meaning when comparing two rules.
STOP = {
    "the", "a", "an", "and", "or", "to", "of", "in", "on", "for", "with",
    "must", "should", "always", "never", "do", "not", "be", "is", "are",
    "use", "using", "when", "if", "it", "this", "that", "you", "your",
}

NEGATIVE = re.compile(r"\b(never|do not|don't|avoid|must not|no)\b", re.I)
POSITIVE = re.compile(r"\b(always|must|ensure|use)\b", re.I)


@dataclass
class Rule:
    text: str
    source: str
    line: int


MODAL = re.compile(r"^(always|never|must|should|do not|don't|ensure)\b\s*", re.I)


def normalise(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[`*_#>-]", " ", text)
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return MODAL.sub("", text).strip()


def keywords(text: str) -> set[str]:
    return {w for w in normalise(text).split() if w not in STOP and len(w) > 2}


def find_rule_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for name in RULE_FILES:
        files.extend(root.rglob(name))
    for d in MEMORY_DIRS:
        for p in root.rglob(d):
            if p.is_dir():
                files.extend(p.rglob("*.md"))
    # Ignore vendored dependencies and the tool's own fixtures.
    return sorted({f for f in files if "node_modules" not in f.parts and "tests" not in f.parts})


def extract_rules(path: Path, root: Path) -> list[Rule]:
    rules: list[Rule] = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return rules
    for i, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not re.match(r"^([-*+]|\d+\.)\s+\S", line):
            continue
        text = re.sub(r"^([-*+]|\d+\.)\s+", "", line).strip()
        if len(text) < 8:
            continue
        rules.append(Rule(text=text, source=str(path.relative_to(root)), line=i))
    return rules


def polarity(text: str) -> str:
    """Positive and negative rules can never be duplicates of each other."""
    return "neg" if NEGATIVE.search(text) else "pos"


def find_duplicates(rules: list[Rule], threshold: float = 0.85) -> list[dict]:
    """Flag a rule as duplicate if it repeats the same instruction.

    Exact matches after normalisation are duplicates. So are near matches:
    "always update the lockfile" and "update the lockfile" are the same rule,
    and paying for it twice is the waste this tool exists to find.
    """
    dups: list[dict] = []
    seen: list[Rule] = []
    for r in rules:
        key = normalise(r.text)
        kw = keywords(r.text)
        for prev in seen:
            if polarity(prev.text) != polarity(r.text):
                continue
            if normalise(prev.text) == key:
                dups.append({"rule": r.text, "first": f"{prev.source}:{prev.line}",
                             "duplicate": f"{r.source}:{r.line}", "similarity": 1.0})
                break
            kwp = keywords(prev.text)
            if not kw or not kwp:
                continue
            score = len(kw & kwp) / len(kw | kwp)
            if score >= threshold:
                dups.append({"rule": r.text, "first": f"{prev.source}:{prev.line}",
                             "duplicate": f"{r.source}:{r.line}", "similarity": round(score, 2)})
                break
        else:
            seen.append(r)
            continue
        seen.append(r)
    return dups


def find_conflicts(rules: list[Rule], threshold: float = 0.6) -> list[dict]:
    conflicts: list[dict] = []
    for i, a in enumerate(rules):
        for b in rules[i + 1:]:
            if a.text == b.text:
                continue
            if bool(NEGATIVE.search(a.text)) == bool(NEGATIVE.search(b.text)):
                continue  # same polarity, cannot contradict
            ka, kb = keywords(a.text), keywords(b.text)
            if not ka or not kb:
                continue
            overlap = len(ka & kb) / len(ka | kb)
            if overlap >= threshold:
                conflicts.append({
                    "rule_a": a.text, "at_a": f"{a.source}:{a.line}",
                    "rule_b": b.text, "at_b": f"{b.source}:{b.line}",
                    "overlap": round(overlap, 2),
                })
    return conflicts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Reconcile AI agent rules across a repo.")
    ap.add_argument("root", nargs="?", default=".", help="repository root")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--strict", action="store_true", help="fail on conflicts only")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    files = find_rule_files(root)
    rules: list[Rule] = []
    for f in files:
        rules.extend(extract_rules(f, root))

    duplicates = find_duplicates(rules)
    conflicts = find_conflicts(rules)

    if args.json:
        print(json.dumps({
            "files": [str(f.relative_to(root)) for f in files],
            "rules": len(rules),
            "duplicates": duplicates,
            "conflicts": conflicts,
        }, indent=2))
    else:
        print(f"Scanned {len(files)} rule file(s), found {len(rules)} rules.")
        if duplicates:
            print(f"\nDuplicates ({len(duplicates)}):")
            for d in duplicates:
                print(f"  - {d['rule']}")
                print(f"    {d['first']}  ==  {d['duplicate']}  similarity={d.get('similarity')}")
        if conflicts:
            print(f"\nPossible contradictions ({len(conflicts)}):")
            for c in conflicts:
                print(f"  - {c['rule_a']}  ({c['at_a']})")
                print(f"    vs {c['rule_b']}  ({c['at_b']})  overlap={c['overlap']}")
        if not duplicates and not conflicts:
            print("\nRule set is consistent.")

    failing = bool(conflicts) if args.strict else bool(duplicates or conflicts)
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
