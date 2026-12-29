"""Terminal output."""
import json
import sys

COLORS = {"green": "\033[32m", "yellow": "\033[33m", "red": "\033[31m", "none": "\033[2m"}
ICONS = {"green": "✓", "yellow": "!", "red": "✗"}


def paint(text, lvl):
    return f"{COLORS[lvl]}{text}\033[0m" if sys.stdout.isatty() else text


def print_plugin(p):
    title = p.get("title", p["name"].capitalize())
    if p.get("skipped"):
        print(f"  {title}: {p['reason']}")
        return
    if p.get("error"):
        print(f"  {title}: plugin error ({p['error']})")
        return
    print(f"  {title}: {p['summary']}")
    for s in p.get("suggestions", []):
        print(f"    - {s['text']}")
    if p.get("minor"):
        print(f"    Minor: {p['minor']}")


def ai_line(ai):
    if ai["score"] is None:
        return paint(f"AI-likeness: {ai['note']}", "none")
    top = ", ".join(f"{s['label']} ({s['value']})" for s in ai["signals"][:3] if s["strength"])
    return (paint(f"AI-likeness: {ai['score']}/100 ({ai['band']})", ai["level"])
            + (f" — top signals: {top}" if top else ""))


def print_human(report):
    print(report["file"], f"[{report.get('profile', 'blog')}]")
    for res in report["results"]:
        for f in res["findings"]:
            where = f"line {f['line']}" if f["line"] else "document"
            icon = paint(ICONS[res["level"]], res["level"])
            print(f"  {icon} {res['id']:<20} {res['severity']:<10} {where:<9} "
                  f"{f['match']!r:<40} {f['message']}")
    print("  " + "  ".join(paint(f"{c}: {v['passed']}/{v['total']}", v["level"])
                           for c, v in report["summary"].items()))
    if report.get("ai_likeness"):
        print("  " + ai_line(report["ai_likeness"]))
    for p in report.get("plugins", {}).values():
        print_plugin(p)


def emit(reports, as_json):
    if as_json:
        json.dump(reports if len(reports) > 1 else reports[0], sys.stdout, indent=2, ensure_ascii=False)
        print()
        return
    for r in reports:
        print_human(r)
        print()
