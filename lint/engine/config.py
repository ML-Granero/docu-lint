"""Site settings and the merged rule set.

Everything about one company's blog lives in site.json (or the file named by
$BLOG_SITE_CONFIG): the website repo, its published branch and folders, the
house voice guide, the Quarry server, and which plugins are on. rules.json holds
only generic rules. A plugin is either code (plugins/<name>/<name>.py, advisory)
or a rule pack (plugins/<name>/rules.json, extra rules), and runs only when the
site turns it on.
"""
import json
import os
from pathlib import Path

LINT = Path(__file__).resolve().parents[1]
PLUGINS = LINT / "plugins"
REPO_ROOT = LINT.parent  # the checkout this tool lives in


def site():
    """The site settings, or {} when there's no site.json (generic use: no website checks)."""
    path = Path(os.environ.get("BLOG_SITE_CONFIG") or LINT / "site.json")
    return json.loads(path.read_text()) if path.exists() else {}


def site_path(key, default=None):
    """A path setting from site.json, resolved from the checkout root when relative."""
    value = site().get(key, default)
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.is_absolute() else REPO_ROOT / path


def _pack(name):
    path = PLUGINS / name / "rules.json"
    return json.loads(path.read_text())["rules"] if path.exists() else None


def profiles():
    return json.loads((LINT / "profiles.json").read_text())


def load_rules(path=None, profile="blog"):
    """rules.json plus the rule packs the site turns on; "plugins" lists the code plugins."""
    rules = json.loads(Path(path or LINT / "rules.json").read_text())
    choices = profiles()
    if profile not in choices:
        raise ValueError(f"Unknown profile: {profile}")
    settings = choices[profile]
    rules["profile"] = profile
    if profile != "blog":
        excluded = {"we-voice", "concrete-numbers", "short-sentences", "sentence-length", "emdash-density"}
        rules["rules"] = [r for r in rules["rules"] if r["id"] not in excluded]
        rules["baseline"] = settings["description"]
        for rule in rules["rules"]:
            if rule["type"] == "headings":
                rule.update(allow_title=True, message="Avoid skipped heading levels.")
    rules["rules"].extend(settings.get("rules", []))
    plugins = {**rules.get("plugins", {}), **site().get("plugins", {})}
    if profile != "blog":
        plugins.pop("rooms", None)
    code, packs = {}, []
    for name, cfg in plugins.items():
        on = cfg.get("enabled", True)
        pack = _pack(name)
        if pack is not None:
            packs.append(name)
            if on:
                rules["rules"] += [dict(r, plugin=name) for r in pack]
        if (PLUGINS / name / f"{name}.py").exists():
            code[name] = cfg
    rules["plugins"], rules["packs"] = code, packs
    return rules
