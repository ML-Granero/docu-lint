#!/usr/bin/env python3
"""Lint a document against rules.json. Reports findings; never blocks.

Usage:
  lint.py POST.md [--skip PLUGIN[,PLUGIN]] [--rules rules.json] [--json] [--site-ref REF]

Plugins are turned on per site in site.json. A code plugin
(plugins/<name>/<name>.py) is advisory: its results never change rule scores. A
rule pack (plugins/<name>/rules.json) adds rules. --skip leaves either out.

Inside a post, HTML comments switch rules off:
  <!-- lint disable rule-a rule-b -->   from here on (no ids: all rules)
  <!-- lint enable rule-a -->           back on (no ids: all rules)
  <!-- lint ignore rule-a -->           the next paragraph only
A disable anywhere also turns off that rule's whole-post findings.

The work happens in engine/; this file is the entry point and keeps the names
the browser view and tests use.
"""
import argparse
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import engine  # noqa: E402
from engine import ai, config, grading, output, plugins, rules as rule_checks, text  # noqa: E402
from engine.tools import (SITE_MISSING, WEBSITE_REMOTE, ToolError, asset_exists,  # noqa: E402,F401
                          find_site_repo, repo_of, tool)
from engine.text import directives, find, load_post, mask, metrics  # noqa: E402,F401


def reload_engine():
    """Pick up edits to engine/ without restarting (used by the browser view)."""
    for name in engine.MODULES:
        importlib.reload(importlib.import_module(f"engine.{name}"))


def run(post, rules, site_ref=None, skip=()):
    ctx = text.read_post(post, site_ref)
    results = [rule_checks.evaluate(r, ctx) for r in rules["rules"] if r.get("plugin") not in skip]
    report = {"profile": rules.get("profile", "blog"), "file": str(post), "slug": ctx["slug"], "metrics": ctx["metrics"],
              "summary": grading.summarize(results), "results": results}
    if "ai_likeness" in rules:
        report["ai_likeness"] = ai.ai_likeness(ctx["prose"], ctx["metrics"], rules["ai_likeness"])
    report["plugins"] = plugins.run_plugins(post, ctx["fm"], rules, skip)
    return report


def parse_args():
    profiles = config.profiles()
    ap = argparse.ArgumentParser(description="Docu Lint checks plain text, Markdown and MDX.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="\n".join(f"{k}: {v['description']}" for k, v in profiles.items()))
    ap.add_argument("--profile", choices=profiles, default="blog", help="writing profile (default: blog)")
    ap.add_argument("posts", nargs="+")
    ap.add_argument("--skip", default="", metavar="PLUGIN[,PLUGIN]",
                    help="plugins to leave out of this run, e.g. --skip rooms")
    ap.add_argument("--rules", default=HERE / "rules.json")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--site-ref", help="website git ref to check assets against (e.g. a PR branch)")
    a = ap.parse_args()
    rules = config.load_rules(a.rules, a.profile)
    skip = {s.strip() for s in a.skip.split(",") if s.strip()}
    available = {p.name for p in config.PLUGINS.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))}
    unknown = skip - available
    if unknown:
        ap.error(f"unknown plugin(s): {', '.join(sorted(unknown))}; available: {', '.join(sorted(available)) or 'none'}")
    return a, rules, skip


def main():
    a, rules, skip = parse_args()
    try:
        output.emit([run(p, rules, a.site_ref, skip) for p in a.posts], a.json)
    except (ValueError, OSError) as exc:
        sys.exit(f"Docu Lint: {exc}")


if __name__ == "__main__":
    main()
