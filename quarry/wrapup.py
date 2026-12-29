"""The end of a round: status (is the writer done?), compare, and save to the post's PR."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE.parent / "lint"))

import save  # noqa: E402
from client import Doc, parse_doc_url  # noqa: E402
from compare import compare  # noqa: E402
from docstate import still_open, waiting  # noqa: E402
from engine import config  # noqa: E402
from notes import GUIDE_PREFIXES  # noqa: E402
from title import restore_title  # noqa: E402


def compare_cmd(a):
    review = json.loads(Path(a.review).read_text())
    doc = Doc(*parse_doc_url(review["doc"]))
    path, out = compare(review, Path(a.review), restore_title(doc.markdown()), config.load_rules(),
                        set(a.skip.split(",")) - {""})
    print("\n".join(out))
    doc.resolve_guide(*GUIDE_PREFIXES)  # the round is over; the note said it would stay until now
    try:
        path = path.relative_to(ROOT)
    except ValueError:
        pass
    print(f"Updated version: {path}")


def save_cmd(a):
    """Commit the Quarry version to the post's website PR (asked once, by the agent, before this runs)."""
    review = json.loads(Path(a.review).read_text())
    n = save.pr_number(review)
    if n is None:
        sys.exit("This post isn't from a website PR, so there's nothing to save to. Its Quarry version is in the "
                 "folder compare printed.")
    rules = config.load_rules()
    text = restore_title(Doc(*parse_doc_url(review["doc"])).markdown())
    name = Path(review["post"]).name
    try:
        info = save.check_pr(n, review)
        _, comparison = compare(review, Path(a.review), text, rules, {"rooms"})
        sha = save.commit_and_push(save.site_repo(), info, name, text, save.message(name, comparison[1:]))
    except save.SaveError as e:
        sys.exit(f"Not saved. {e}")
    if not sha:
        print(f"Nothing to save: PR #{n} already has this version.")
        return
    review["saved"] = sha
    Path(a.review).write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n")
    print(f"Saved as commit {sha[:9]} on PR #{n}: {info['url']}")
    print(f"Ask the writer: want me to run the blog lint on the new version? "
          f"(lint view: ?source=pr&pr={n}&file={name})")


def status(a):
    """Whether the writer is done in Quarry: nothing open except the guide note."""
    review = json.loads(Path(a.review).read_text())
    doc_review = Doc(*parse_doc_url(review["doc"])).review()
    sugg, comm = still_open(doc_review, GUIDE_PREFIXES)
    if not (sugg or comm):
        print("done")
        return
    print(f"open: {sugg} suggestions, {comm} comments")
    for c in waiting(doc_review):
        last = (c.get("replies") or [c])[-1]
        print(f"  waiting for an answer, on \"{(c.get('quote') or '')[:50]}\": {(last.get('body') or '')[:120]}")
