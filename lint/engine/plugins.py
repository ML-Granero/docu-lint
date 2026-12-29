"""Running advisory plugins (plugins/<name>/<name>.py)."""
import importlib.util
from pathlib import Path
from .text import read_text

PLUGINS = Path(__file__).resolve().parents[1] / "plugins"


def _run_one(name, ctx):
    path = PLUGINS / name / f"{name}.py"
    try:
        spec = importlib.util.spec_from_file_location(f"lint_plugin_{name}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run(ctx)
    except Exception as e:  # a broken plugin never breaks the lint
        return {"name": name, "error": f"{type(e).__name__}: {e}"}


def run_plugins(post, fm, rules, skip=()):
    """Run each enabled plugin that isn't skipped. Advisory: results are shown as-is."""
    ctx = {"path": str(post), "slug": Path(post).stem, "frontmatter": fm,
           "lines": read_text(post).split("\n")}
    out = {}
    for name, cfg in rules.get("plugins", {}).items():
        if name in skip or not cfg.get("enabled", True):
            out[name] = {"name": name, "skipped": True,
                         "reason": "skipped" if name in skip else "disabled in site.json"}
        else:
            out[name] = _run_one(name, ctx)
    return out
