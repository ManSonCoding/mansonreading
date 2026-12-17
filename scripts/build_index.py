#!/usr/bin/env python3
"""books/ 아래 독후감의 맨 위 정보 블록(HTML 주석 또는 frontmatter)을 읽어 README.md의 목록을 다시 만든다."""
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
START, END = "<!-- INDEX:START -->", "<!-- INDEX:END -->"


def read_meta(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^(?:---|<!--)\n(.*?)\n(?:---|-->)\n", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip().strip("\"'")
    return meta


def cell(value):
    return str(value).replace("|", "\\|")


def build():
    rows = []
    for path in sorted((ROOT / "books").rglob("*.md")):
        meta = read_meta(path)
        rel = path.relative_to(ROOT).as_posix()
        try:
            n = max(0, min(5, int(meta.get("rating", 0))))
            stars = "★" * n + "☆" * (5 - n) if n else ""
        except ValueError:
            stars = ""
        rows.append((
            meta.get("read", ""),
            "| {read} | [{title}]({link}) | {author} | {stars} | {oneline} |".format(
                read=cell(meta.get("read", "")),
                title=cell(meta.get("title", path.stem)),
                link=quote(rel),
                author=cell(meta.get("author", "")),
                stars=stars,
                oneline=cell(meta.get("oneline", "")),
            ),
        ))
    rows.sort(key=lambda r: r[0], reverse=True)
    if not rows:
        return "아직 올린 독후감이 없습니다."
    reading = sum(1 for r in rows if not r[0][:1].isdigit())
    head = "읽은 책 {}권{}\n\n| 읽은 날 | 책 | 저자 | 별점 | 한 줄 평 |\n|---|---|---|---|---|\n".format(len(rows) - reading, ", 읽는 중 {}권".format(reading) if reading else "")
    return head + "\n".join(r[1] for r in rows)


def main():
    text = README.read_text(encoding="utf-8")
    if START not in text or END not in text:
        sys.exit("README.md에 목록 표시(INDEX:START/END)가 없습니다.")
    before = text.split(START)[0]
    after = text.split(END)[1]
    README.write_text(before + START + "\n" + build() + "\n" + END + after, encoding="utf-8")


if __name__ == "__main__":
    main()
