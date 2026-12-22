"""Refresh the profile from the two GitHub Readme Stats SVG outputs."""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
COLORS = ("var(--accent)", "#DDDDE1", "#91A2BA", "#90C8B3", "#CDA790", "#C891AA")


def read_data(stats_path, languages_path):
    stats = ET.parse(stats_path)
    metrics = []
    for key in ("commits", "prs", "stars", "issues"):
        value = stats.findtext(f".//*[@data-testid='{key}']", "").strip()
        if not re.fullmatch(r"[0-9]+(?:[.,][0-9]+)*[kKmM]?", value):
            raise ValueError(f"Missing or invalid {key}")
        metrics.append(value)

    languages = []
    for node in ET.parse(languages_path).findall(".//*[@data-testid='lang-name']"):
        name, percent = node.text.strip().rsplit(" ", 1)
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?%", percent):
            raise ValueError("Invalid language percentage")
        languages.append((name, float(percent[:-1])))
    if not 1 <= len(languages) <= len(COLORS) or abs(sum(p for _, p in languages) - 100) > 0.1:
        raise ValueError("Incomplete language distribution")
    return metrics, languages


def language_chart(languages, mobile):
    # Reserve the inter-segment gaps, then normalize rounding errors.
    available = (344 if mobile else 800) - 2 * (len(languages) - 1)
    total = sum(p for _, p in languages)
    x, y = 20, 162 if mobile else 86
    labels = [f"{name} {p:.2f}%" for name, p in languages]
    weights = [len(label) + 3 for label in labels]
    rows = []
    for i, (name, percent) in enumerate(languages):
        width = available * percent / total
        color = COLORS[i]
        if mobile:
            left, baseline, space = 20 + 181 * (i % 2), 199 + 30 * (i // 2), 150
        else:
            left = 20 + round(800 * sum(weights[:i]) / sum(weights))
            baseline, space = 123, 800 * weights[i] / sum(weights) - 21
        size = 14 if mobile else 13
        fit = f' textLength="{space:.1f}" lengthAdjust="spacingAndGlyphs"' if len(labels[i]) * size * .58 > space else ""
        rows.extend([
            f'<rect x="{x:.2f}" y="{y}" width="{width:.2f}" height="8" rx="2" class="grow" fill="{color}"/>',
            f'<circle cx="{left+4}" cy="{baseline-5}" r="4" fill="{color}"/>',
            f'<text x="{left+15}" y="{baseline}" font-size="{size}" fill="#C5C6D0"{fit}>{escape(labels[i])}</text>',
        ])
        x += width + 2
    return "\n".join(rows)


def replace_once(pattern, replacement, text):
    updated, count = re.subn(pattern, lambda _: replacement, text, flags=re.S)
    if count != 1:
        raise ValueError(f"Expected one match for {pattern}")
    return updated


def render(svg, metrics, languages, mobile):
    values = iter(metrics)
    svg, count = re.subn(r'(<text [^>]*class="metric"[^>]*>)[^<]*',
                         lambda m: m[1] + next(values), svg)
    if count != len(metrics):
        raise ValueError("Unexpected metric layout")
    chart = language_chart(languages, mobile)
    svg = replace_once(r'<g id="languages">.*?</g>', f'<g id="languages">\n{chart}\n</g>', svg)
    ET.fromstring(svg)
    return svg


def main(stats_path, languages_path):
    metrics, languages = read_data(stats_path, languages_path)
    pending = {}
    for suffix in ("", "-mobile"):
        path = ROOT / f"assets/preview/stats{suffix}.svg"
        pending[path] = render(path.read_text(encoding="utf-8"), metrics, languages, bool(suffix))

    commits, prs, stars, issues = metrics
    alt = f"{commits} commits, {prs} pull requests, {stars} stars earned, {issues} issues. Top languages: "
    alt += ", ".join(f"{name} {p:.2f}%" for name, p in languages) + "."
    readme = ROOT / "README.md"
    pending[readme] = replace_once(r'(?<=src="assets/preview/stats.svg" alt=")[^"]*',
                                   escape(alt, {'"': '&quot;'}), readme.read_text(encoding="utf-8"))
    for path, content in pending.items():
        path.write_bytes(content.encode("utf-8"))
    print(alt)


if __name__ == "__main__":
    main(*sys.argv[1:])
