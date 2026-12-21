"""Run python scripts/theme.py after editing theme.json. No dependencies."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLE = re.compile(r'<style id="theme">.*?</style>', re.DOTALL)


def mix(start, end, amount):
    channels = []
    for pos in (1, 3, 5):
        a = int(start[pos:pos + 2], 16)
        b = int(end[pos:pos + 2], 16)
        channels.append(round(a + (b - a) * amount))
    return "#" + bytes(channels).hex().upper()


def palette():
    colors = json.loads((ROOT / "theme.json").read_text(encoding="utf-8"))
    if set(colors) != {"accent", "background"} or not all(
        isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)
        for value in colors.values()
    ):
        raise ValueError("Expected accent and background as #RRGGBB in theme.json")

    accent, bg = colors["accent"], colors["background"]
    # The light header and selection need a darker shade than the dark cards.
    colors["accent-dark"] = mix(accent, "#000000", 0.48)
    colors["empty"] = mix(bg, "#C6C6DA", 0.13)
    for i, amount in enumerate((0.32, 0.57, 0.80), start=1):
        colors[f"shade-{i}"] = mix(bg, accent, amount)
    return colors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Report stale SVGs without editing")
    args = parser.parse_args()
    colors = palette()
    changed = []
    for path in sorted((ROOT / "assets/preview").glob("*.svg")):
        svg = path.read_text(encoding="utf-8")
        if not STYLE.search(svg):
            continue
        # Each GitHub image is a standalone document. Embed only the variables it uses.
        rules = [f"  --{key}: {value};" for key, value in colors.items()
                 if f"var(--{key})" in svg]
        style = '<style id="theme">\n:root {\n' + "\n".join(rules) + "\n}\n</style>"
        updated = STYLE.sub(style, svg, count=1)
        if updated != svg:
            changed.append(path.name)
            if not args.check:
                path.write_text(updated, encoding="utf-8")

    if args.check and changed:
        raise SystemExit("Run python scripts/theme.py to update " + ", ".join(changed))
    print(f"{len(changed)} SVGs updated")


if __name__ == "__main__":
    main()
