#!/usr/bin/env python3
"""Turn a post's lint results into suggestions and comments in Quarry.

  push.py fix [--server URL]
  push.py prepare POST [--doc URL] [--server URL] [--lint-json FILE] [--skip rooms] [--site-ref REF] [--out FILE]
  push.py preview REVIEW.json
  push.py post REVIEW.json [--agent-name Claude] [--no-browser]
  push.py compare REVIEW.json [--skip rooms]
  push.py status REVIEW.json
  push.py save REVIEW.json

fix runs prepare on the post the lint view's "Fix with my agent" button sent, with
its website ref and skipped plugins; the agent runs it when the writer says "fix".

prepare lints the post (or reads --lint-json), creates a Quarry document from
it, places every finding, and writes REVIEW.json. With --doc it lints the
document's current text instead, so a re-run only raises what's still open.
Nothing is posted. An agent then writes a brief and fills in the agent tasks, following
SUGGEST.md and REWRITE.md.

preview writes the post with every rewrite applied, for the agent's coherence
pass. post requires the brief and a coherence pass on the current preview,
checks the agent's rewrites, and posts everything: script suggestions and
comments signed "Blog lint", agent suggestions signed with --agent-name. It
only adds comments and suggestions; it never edits the post or the document.

compare saves the Quarry document's current text under the post's file name,
lints it, and prints the comparison with the lint at prepare time. save
commits that version to the post's website PR as a new commit (the agent asks
once first). The agent then opens the lint view on it, for the next round.
"""
import argparse
import datetime
import json
import sys
import webbrowser
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lint"))

import anchor  # noqa: E402
import build  # noqa: E402
import gates  # noqa: E402
import save  # noqa: E402
from compare import snapshot  # noqa: E402
from title import restore_title, with_title  # noqa: E402
from docstate import already_open, check_unchanged, pending, still_open, waiting  # noqa: E402,F401
from notes import guide_note  # noqa: E402
import freshness  # noqa: E402
import handoff  # noqa: E402
import lint  # noqa: E402
import verify  # noqa: E402
from wrapup import compare_cmd, save_cmd, status  # noqa: E402
from resolve import check_together, folded, resolve_agent_items  # noqa: E402
from client import Doc, QuarryError, parse_doc_url, server_url  # noqa: E402

from engine import config  # noqa: E402


def pr_head(site_ref):
    """The website PR's head commit when the post comes from a PR, so save can refuse if it moved."""
    if not save.PR_REF.match(site_ref or ""):
        return None
    try:
        return save.head_of(save.site_repo(), {"site_ref": site_ref})
    except save.SaveError:
        return None


def next_review(folder):
    """review.json, or review-2.json, review-3.json… so a new round never overwrites an earlier one."""
    path, n = folder / "review.json", 2
    while path.exists():
        path, n = folder / f"review-{n}.json", n + 1
    return path


def prepare(a):
    post = Path(a.post).resolve()
    rules = config.load_rules()
    out = Path(a.out) if a.out else next_review(ROOT / "tmp" / "blog-quarry" / post.stem)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.doc:  # lint what the document says now, which may differ from the file
        doc = Doc(*parse_doc_url(a.doc))
        post = out.parent / post.name
        post.write_text(restore_title(doc.markdown()))
    else:
        doc = Doc.create(server_url(a.server), with_title(post.read_text()))
    report = (json.loads(Path(a.lint_json).read_text()) if a.lint_json and not a.doc
              else lint.run(post, rules, a.site_ref, skip=set(a.skip.split(",")) - {""}))
    blocks = doc.blocks()
    loc = anchor.Located(post.read_text().split("\n"), blocks["blocks"])
    items = pending(build.build(report, loc, rules), doc.review())
    light = any(it.get("light") for it in items if it.get("rule") == "guide")
    review = {"post": str(post), "site_ref": a.site_ref, "doc": doc.url, "base_clock": blocks["document_clock"],
              "pr_head": pr_head(a.site_ref),
              "prepared": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
              "lint": snapshot(report), "light": light,
              "brief": dict.fromkeys(gates.BRIEF, ""), "coherence": dict.fromkeys(gates.COHERENCE, ""),
              "items": items}
    out.write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n")
    print_summary(review, out)


def fix(a):
    """prepare, on the post the lint view's button sent."""
    request = handoff.take()
    if not request:
        sys.exit("No post waiting: click ✨ Fix with my agent in the lint view first, then say fix.")
    stale = freshness.warning(fetch=False)
    if stale:
        print(f"warning: {stale}")
    prepare(argparse.Namespace(post=str(ROOT / request["post"]), doc=None, server=a.server, lint_json=None,
                               skip=request.get("skip") or "", site_ref=request.get("site_ref"), out=None))


def print_summary(review, out):
    kinds = [it["kind"] for it in review["items"]]
    print(f"Review file: {out}")
    print(f"Script suggestions: {kinds.count('suggestion')}   Comments: {kinds.count('comment')}   "
          f"Agent tasks: {kinds.count('agent')}")
    for i, it in enumerate(review["items"]):
        if it["kind"] == "agent":
            rules = Counter(f["rule"] for f in it["findings"])
            names = ", ".join(f"{r} ×{n}" if n > 1 else r for r, n in sorted(rules.items()))
            quote = it["anchor"]["quote"]
            print(f"  [{i}] {it['scope']}, {names}: \"{quote[:90]}{'…' if len(quote) > 90 else ''}\"")
        elif it["kind"] == "goal":
            print(f"  Goal: {it['goal']}")
    if review.get("light"):
        print("Light review: no serious flags. Propose only small fixes to the flagged spots as minimal edits "
              "(posted as optional tweaks), keep the rest, and lead your message with 'Not much to do here'.")
    print("Nothing is posted yet. Don't share the Quarry document until post opens it with the suggestions.")


def ops_for(item):
    a = item.get("post_anchor") or item["anchor"]
    if item["kind"] == "comment":
        return [{"op": "comment.add", "block_id": a["block_id"], "start": a["start"], "end": a["end"],
                 "body": item["body"], "quote": a["quote"]}]
    return [{"op": "suggestion.add", "block_id": a["block_id"], "start": a["start"], "end": a["end"],
             "replacement": item.get("post_replacement", item["replacement"]), "body": item["body"],
             "quote": a["quote"]}]


def write_guide(review, script, suggestions):
    """The guide note says what to expect, so it's written after the triage, from what will be posted."""
    for it in script:
        if it.get("rule") == "guide":
            others = [x for x in script if x is not it] + suggestions
            it["body"] = guide_note(review.get("light"), nothing=not others,
                                    has_pr=save.pr_number(review) is not None, tweaks=len(others))


def retry_or_note(review, suggestions, checker, retry):
    """Add the combined-result retry, or print its advice for the agent."""
    if retry:
        return
    together, note = check_together(review, suggestions, checker)
    if together:
        retry["all"] = together
    elif note:
        print(note)


def post(a):
    path = Path(a.review)
    review = json.loads(path.read_text())
    if review.get("posted"):
        sys.exit(f"Already posted on {review['posted']}. Run prepare again to review a new version.")
    gap = gates.missing_brief(review) or gates.missing_coherence(review)
    if gap:
        sys.exit(f"Not posted yet. {gap}")
    checker = verify.Checker(review["post"], config.load_rules(), review.get("site_ref"))
    held = gates.cosmetic(review, checker)
    if held:
        sys.exit(f"Not posted yet. {held}.")
    suggestions, agent_comments, retry = resolve_agent_items(review, checker)
    retry_or_note(review, suggestions, checker, retry)
    if retry:
        path.write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n")
        print("Some rewrites didn't pass. Nothing was posted. Revise these once, run preview and the"
              " coherence pass again, then post ([all] means the rewrites together):")
        for i, why in retry.items():
            print(f"  [{i}] {why}")
        sys.exit(2)
    doc = Doc(*parse_doc_url(review["doc"]))
    clock = check_unchanged(doc, review)
    seen = already_open(doc.review())

    def fresh(items):
        return [op for it in items for op in ops_for(it)
                if (op["block_id"], op["quote"], op["body"]) not in seen]

    carried = folded(review, suggestions)
    script = [it for i, it in enumerate(review["items"])
              if it["kind"] in ("suggestion", "comment") and i not in carried] + agent_comments
    write_guide(review, script, suggestions)
    script_ops, agent_ops = fresh(script), fresh(suggestions)
    res = doc.add(script_ops, clock, "Blog lint")
    if agent_ops:
        doc.add(agent_ops, res["document_clock"] if res else clock, a.agent_name)
    review["posted"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    path.write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n")
    n_sugg = sum(op["op"] == "suggestion.add" for op in script_ops)
    print(f"Posted {n_sugg} script suggestions, {len(script_ops) - n_sugg} comments, and "
          f"{len(agent_ops)} {a.agent_name} suggestions.")
    print(f"Open the review: {review['doc']}")
    if not a.no_browser:
        webbrowser.open(review["doc"])


def preview(a):
    path = Path(a.review)
    review = json.loads(path.read_text())
    gap = gates.missing_brief(review)
    if gap:
        sys.exit(f"Write the brief first. {gap}")
    checker = verify.Checker(review["post"], config.load_rules(), review.get("site_ref"))
    lines = gates.write_preview(review, checker, path.with_name("preview.md"))
    path.write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    fx = sub.add_parser("fix", help="prepare the post sent by the lint view's Fix with my agent button")
    fx.add_argument("--server", help="Quarry server (default: $QUARRY_SERVER or site.json)")
    p = sub.add_parser("prepare", help="lint, create the Quarry doc, and write the review file")
    p.add_argument("post")
    p.add_argument("--doc", help="existing Quarry tmp document URL to add to")
    p.add_argument("--server", help="Quarry server (default: $QUARRY_SERVER or site.json)")
    p.add_argument("--lint-json", help="use this lint --json output instead of running the lint")
    p.add_argument("--skip", default="", help="lint plugins to leave out, e.g. rooms")
    p.add_argument("--site-ref", help="website git ref to check pictures against (a PR post: refs/remotes/origin/pr/<n>)")
    p.add_argument("--out", help="review file path (default: tmp/blog-quarry/<post>/review.json)")
    v = sub.add_parser("preview", help="write the post with every rewrite applied, for the coherence pass")
    v.add_argument("review")
    c = sub.add_parser("compare", help="lint the Quarry version now and compare it with the start")
    c.add_argument("review")
    c.add_argument("--skip", default="", help="lint plugins to leave out, e.g. rooms")
    st = sub.add_parser("status", help="print 'done' when nothing but the guide note is open in Quarry")
    st.add_argument("review")
    sv = sub.add_parser("save", help="commit the Quarry version to the post's website PR")
    sv.add_argument("review")
    q = sub.add_parser("post", help="check the agent's rewrites and post everything")
    q.add_argument("review")
    q.add_argument("--agent-name", default="Claude", help="signature for agent suggestions (Claude, Codex)")
    q.add_argument("--no-browser", action="store_true", help="print the document URL without opening it")
    a = ap.parse_args()
    try:
        {"fix": fix, "prepare": prepare, "preview": preview, "post": post, "compare": compare_cmd, "save": save_cmd,
         "status": status}[a.cmd](a)
    except QuarryError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
