"""Step 2 - Parse the MedlinePlus Health Topics XML into clean JSONL.

Download the XML first (free, public domain):
  https://medlineplus.gov/xml.html  ->  "Health Topic XML" (file named mplus_topics_YYYY-MM-DD.xml)
Put it in data/raw/, then run:
  python -m src.ingest                       # picks the newest mplus_topics_*.xml in data/raw
  python -m src.ingest --xml path/to/file.xml
"""
import argparse
import html
import json
import re
from pathlib import Path

from lxml import etree

from src.config import RAW_DIR, TOPICS_FILE

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")


def html_to_text(raw: str) -> str:
    """full-summary is HTML; keep paragraph/list breaks, drop tags."""
    if not raw:
        return ""
    text = re.sub(r"(?i)</(p|li|h\d)>|<br\s*/?>", "\n", raw)
    text = re.sub(r"(?i)<li[^>]*>", "- ", text)
    text = html.unescape(TAG_RE.sub("", text))
    lines = [SPACE_RE.sub(" ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def parse_topics(xml_path: Path, language: str = "English"):
    tree = etree.parse(str(xml_path))
    for topic in tree.getroot().iter("health-topic"):
        if topic.get("language") != language:
            continue
        summary = html_to_text(topic.findtext("full-summary") or "")
        if not summary:
            continue
        yield {
            "id": topic.get("id"),
            "title": topic.get("title"),
            "url": topic.get("url"),
            "groups": [g.text for g in topic.findall("group") if g.text],
            "also_called": [a.text for a in topic.findall("also-called") if a.text],
            "text": summary,
        }


def find_latest_xml() -> Path:
    files = sorted(RAW_DIR.glob("mplus_topics_*.xml"))
    if not files:
        raise SystemExit(f"No mplus_topics_*.xml found in {RAW_DIR}. Download it from https://medlineplus.gov/xml.html")
    return files[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", type=Path, help="Path to MedlinePlus XML")
    ap.add_argument("--out", type=Path, default=TOPICS_FILE)
    args = ap.parse_args()

    xml_path = args.xml or find_latest_xml()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with args.out.open("w", encoding="utf-8") as f:
        for doc in parse_topics(xml_path):
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
            count += 1
    print(f"Parsed {count} English topics from {xml_path.name} -> {args.out}")


if __name__ == "__main__":
    main()
