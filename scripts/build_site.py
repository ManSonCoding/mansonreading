#!/usr/bin/env python3
"""books/ 아래 독후감을 읽어 _site/ 에 홈페이지를 만든다. (pip install markdown 필요)"""
import html
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

import markdown

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_index import ROOT, read_meta  # noqa: E402

SITE = ROOT / "_site"
REPO_URL = "https://github.com/ManSonCoding/mansonreading"
SITE_URL = "https://mansoncoding.github.io/mansonreading"
SITE_NAME = "mansonreading"
TAGLINE = "읽은 책의 독후감을 쌓아 두는 곳"


def gh_slug(value, separator="-"):
    """GitHub와 같은 방식으로 소제목 주소를 만든다. 글 안의 목차 링크가 그대로 통하게 하기 위함."""
    return re.sub(r"[^\w\- ]", "", value.strip().lower()).replace(" ", separator)


def render(text):
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists"],
        extension_configs={"toc": {"slugify": gh_slug}},
    )
    # 빈 줄로 나뉜 인용 상자 두 개가 하나로 합쳐지지 않게 사이에 주석을 넣는다
    text = re.sub(r"(\n>[^\n]*\n)\n(?=>)", r"\1\n<!-- -->\n\n", text)
    out = md.convert(text)
    out = re.sub(
        r"<blockquote>\s*<p>\[!(\w+)\]\s*",
        lambda m: '<blockquote class="alert alert-%s"><p>' % m.group(1).lower(),
        out,
    )
    out = re.sub(
        r'<pre><code class="language-mermaid">(.*?)</code></pre>',
        r'<pre class="mermaid">\1</pre>',
        out,
        flags=re.S,
    )
    out = re.sub(
        r'<img alt="([^"]*)" src="https://img\.shields\.io[^"]*"\s*/?>',
        r'<span class="badge">\1</span>',
        out,
    )
    return out.replace("🟠 ", "")


def render_body(text):
    text = re.sub(r"^(?:---|<!--)\n.*?\n(?:---|-->)\n", "", text, count=1, flags=re.S)
    text = re.sub(r'<div align="center">.*?</div>', "", text, flags=re.S)
    text = re.sub(r"(\n---\s*)+$", "\n", text.rstrip() + "\n")
    parts = re.split(r"<!-- fable:(start|end) -->", text)
    out, in_fable = [], False
    for part in parts:
        if part == "start":
            in_fable = True
        elif part == "end":
            in_fable = False
        elif part.strip():
            chunk = re.sub(r"(\n---\s*)+$", "\n", part.rstrip() + "\n") if in_fable else part
            rendered = render(chunk)
            out.append('<section class="fable">%s</section>' % rendered if in_fable else rendered)
    return "\n".join(out)


def stars(meta):
    try:
        n = max(0, min(5, int(meta.get("rating", 0))))
    except ValueError:
        n = 0
    return "★" * n + "☆" * (5 - n) if n else ""


def tags(meta):
    raw = meta.get("tags", "").strip("[]")
    return [t.strip() for t in raw.split(",") if t.strip()]


def page(title, description, body, root, url):
    e = html.escape
    return """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="article">
<meta property="og:url" content="{url}">
<link rel="canonical" href="{url}">
<link rel="stylesheet" href="{root}style.css">
</head>
<body>
<header class="site-header">
  <a class="site-name" href="{root}">{site}</a>
  <a class="repo-link" href="{repo}">GitHub에서 보기</a>
</header>
<main>
{body}
</main>
<footer class="site-footer">
  <a href="{root}">독후감 목록</a> · <a href="{repo}">GitHub 저장소</a>
</footer>
{mermaid}
</body>
</html>
""".format(
        title=e(title),
        desc=e(description),
        url=e(url),
        root=root,
        site=SITE_NAME,
        repo=REPO_URL,
        body=body,
        mermaid=MERMAID if 'class="mermaid"' in body else "",
    )


MERMAID = """<script type="module">
import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";
const dark = matchMedia("(prefers-color-scheme: dark)").matches;
mermaid.initialize({ startOnLoad: true, theme: dark ? "dark" : "neutral" });
</script>"""


def build():
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    shutil.copy(ROOT / "site" / "style.css", SITE / "style.css")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")

    e = html.escape
    books = []
    for path in sorted((ROOT / "books").rglob("*.md")):
        meta = read_meta(path)
        slug = meta.get("slug") or path.stem.replace(" ", "-")
        full = meta.get("title", path.stem)
        title, _, subtitle = full.partition(" - ")
        books.append({"path": path, "meta": meta, "slug": slug, "title": title, "subtitle": subtitle, "full": full})
    books.sort(key=lambda b: b["meta"].get("read", ""), reverse=True)

    urls = [SITE_URL + "/"]
    for b in books:
        meta = b["meta"]
        source = REPO_URL + "/blob/main/" + quote(b["path"].relative_to(ROOT).as_posix())
        byline = " · ".join(x for x in [meta.get("author", "") + " 지음" if meta.get("author") else "", meta.get("publisher", "")] if x)
        info = " · ".join(x for x in ["읽은 날 " + meta["read"] if meta.get("read") else "", stars(meta)] if x)
        head = """<header class="book-head">
<h1>{title}</h1>
{subtitle}
<p class="byline">{byline}</p>
<p class="byline">{info}</p>
<p class="tags">{tags}</p>
</header>""".format(
            title=e(b["title"]),
            subtitle='<p class="subtitle">%s</p>' % e(b["subtitle"]) if b["subtitle"] else "",
            byline=e(byline),
            info=e(info),
            tags="".join("<span>%s</span>" % e(t) for t in tags(meta)),
        )
        body = head + '\n<article class="prose">\n' + render_body(b["path"].read_text(encoding="utf-8")) + "\n</article>\n"
        body += '<p class="source"><a href="%s">이 글의 원문(Markdown) 보기</a></p>' % e(source)
        url = "%s/books/%s/" % (SITE_URL, b["slug"])
        out = SITE / "books" / b["slug"]
        out.mkdir(parents=True)
        (out / "index.html").write_text(
            page("%s | %s" % (b["full"], SITE_NAME), meta.get("oneline", ""), body, "../../", url), encoding="utf-8"
        )
        urls.append(url)

    cards = []
    for b in books:
        meta = b["meta"]
        cards.append(
            """<a class="card" href="books/{slug}/">
<p class="card-meta">{read}<span class="stars">{stars}</span></p>
<h2>{title}</h2>
{subtitle}
<p class="card-author">{author}</p>
<p class="card-oneline">{oneline}</p>
</a>""".format(
                slug=b["slug"],
                read=e(meta.get("read", "")),
                stars=stars(meta),
                title=e(b["title"]),
                subtitle='<p class="card-subtitle">%s</p>' % e(b["subtitle"]) if b["subtitle"] else "",
                author=e(meta.get("author", "")),
                oneline=e(meta.get("oneline", "")),
            )
        )
    index = """<header class="home-head">
<h1>{name}</h1>
<p class="subtitle">{tagline}</p>
<p class="byline">책 한 권에 글 하나. 읽고, 반박하고, 거기서 파생된 생각까지 적습니다.</p>
<p class="count">총 {n}권</p>
</header>
<div class="cards">
{cards}
</div>""".format(name=SITE_NAME, tagline=TAGLINE, n=len(books), cards="\n".join(cards) or "<p>아직 올린 독후감이 없습니다.</p>")
    (SITE / "index.html").write_text(page(SITE_NAME + " | " + TAGLINE, TAGLINE, index, "./", SITE_URL + "/"), encoding="utf-8")

    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sitemap += "".join("  <url><loc>%s</loc></url>\n" % u for u in urls) + "</urlset>\n"
    (SITE / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    print("%d권, %s 에 생성" % (len(books), SITE))


if __name__ == "__main__":
    build()
