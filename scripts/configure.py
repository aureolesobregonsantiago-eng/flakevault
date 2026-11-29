"""Fill every REPLACE_* placeholder from environment variables, validating each value.
Used by scripts/launch.sh. Safe to run more than once (idempotent once filled)."""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UUID4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I)
SPEC = {  # placeholder -> (env var, validator, help)
    "REPLACE_WITH_POLAR_ORG_UUID":   ("POLAR_ORG_ID", UUID4.match, "Polar org UUID (Settings)"),
    "REPLACE_WITH_PRO_BENEFIT_UUID": ("PRO_BENEFIT_ID", UUID4.match, "License Keys benefit UUID of Pro"),
    "REPLACE_WITH_TEAM_BENEFIT_UUID":("TEAM_BENEFIT_ID", UUID4.match, "License Keys benefit UUID of Team"),
    "REPLACE_POLAR_CHECKOUT_PRO":    ("POLAR_CHECKOUT_PRO", lambda v: v.startswith("https://"), "Polar checkout link, Pro"),
    "REPLACE_POLAR_CHECKOUT_TEAM":   ("POLAR_CHECKOUT_TEAM", lambda v: v.startswith("https://"), "Polar checkout link, Team"),
    "REPLACE_SUPPORT_EMAIL":         ("SUPPORT_EMAIL", lambda v: re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v), "support email"),
    "REPLACE_GITHUB_USER":           ("GITHUB_USER", lambda v: re.match(r"^[A-Za-z0-9-]{1,39}$", v), "GitHub username"),
}
SKIP_DIRS = {".git", ".venv", ".launch-venv", "dist", "build", "__pycache__"}
SKIP_FILES = {"configure.py", "launch.sh", "launch.env", "launch.env.example"}


def main() -> int:
    errors = []
    values = {}
    for ph, (env, ok, help_) in SPEC.items():
        v = os.environ.get(env, "").strip()
        if not v or not ok(v):
            errors.append(f"  {env}: missing/invalid ({help_})")
        values[ph] = v
    if len({values["REPLACE_WITH_PRO_BENEFIT_UUID"], values["REPLACE_WITH_TEAM_BENEFIT_UUID"]}) < 2:
        errors.append("  PRO_BENEFIT_ID and TEAM_BENEFIT_ID must differ")
    if errors:
        print("configure: fix these values in launch.env:\n" + "\n".join(errors), file=sys.stderr)
        return 1
    changed = 0
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.endswith(".egg-info")]
        for fn in files:
            if fn in SKIP_FILES or not fn.endswith((".py", ".md", ".html", ".yml", ".toml", ".txt", ".xml")):
                continue
            p = os.path.join(d, fn)
            s = open(p, encoding="utf-8").read()
            t = s
            for ph, v in values.items():
                t = t.replace(ph, v)
            if t != s:
                open(p, "w", encoding="utf-8").write(t)
                changed += 1
    left = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.endswith(".egg-info")]
        for fn in files:
            if fn in SKIP_FILES:
                continue
            try:
                if "REPLACE_" in open(os.path.join(d, fn), encoding="utf-8").read():
                    left.append(os.path.relpath(os.path.join(d, fn), ROOT))
            except (UnicodeDecodeError, OSError):
                pass
    if left:
        print("configure: placeholders still present in: " + ", ".join(left), file=sys.stderr)
        return 1
    print(f"configure: filled placeholders in {changed} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
