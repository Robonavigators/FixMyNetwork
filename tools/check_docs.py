"""Check required public documentation and simple Markdown relative links."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "README.md", "AGENTS.md", "PROMPT.md", "CLAUDE.md", "GEMINI.md",
    "LICENSE", "CONTRIBUTING.md", "SECURITY.md", "CHANGELOG.md", "ROADMAP.md",
)
INLINE = re.compile(r"!?\[[^\]\n]*\]\((?:<([^>\n]+)>|([^ \t\n)]+))")


def main():
    errors = [f"Required file missing: {p}" for p in REQUIRED if not (ROOT / p).is_file()]
    for path in ROOT.rglob("*.md"):
        if {".git", ".venv", "node_modules"}.intersection(path.relative_to(ROOT).parts):
            continue
        content = path.read_text(encoding="utf-8")
        content = re.sub(r"(?ms)^[ ]{0,3}([\x60~]{3,})[^\n]*\n.*?^[ ]{0,3}\1[ \t]*$", "", content)
        for match in INLINE.finditer(content):
            raw = match.group(1) or match.group(2)
            url = urlsplit(raw)
            if url.scheme or url.netloc or not url.path:
                continue
            relative = unquote(url.path)
            target = (ROOT / relative.lstrip("/")) if relative.startswith("/") else (path.parent / relative)
            if not target.resolve().is_relative_to(ROOT) or not target.exists():
                errors.append(f"{path.relative_to(ROOT)}: broken local link {raw}")
    if errors:
        raise SystemExit("\n".join(errors))
    print("Required documentation and relative links verified.")


if __name__ == "__main__":
    main()
