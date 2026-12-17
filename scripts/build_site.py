#!/usr/bin/env python3
"""books/ 아래 독후감을 읽어 _site/ 에 홈페이지를 만든다. (pip install markdown 필요)"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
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
SUBLINE = "책 한 권에 글 하나. 읽고, 반박하고, 거기서 파생된 생각까지 적습니다."
# 책마다 표지 색을 하나씩 고른다 (주소용 이름으로 정해져 늘 같은 색이 나온다)
COVERS = ["#1f4d3a", "#22304f", "#6b2230", "#7a4e10", "#1d5560", "#3a3632"]

e = html.escape


def gh_slug(value, separator="-"):
    """GitHub와 같은 방식으로 소제목 주소를 만든다. 글 안의 링크가 그대로 통하게 하기 위함."""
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
        r'<p><img alt="([^"]*)" src="https://img\.shields\.io[^"]*"\s*/?></p>',
        r'<p class="fable-tab"><span>\1</span></p>',
        out,
    )
    out = out.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    return out.replace("🟠 ", "")


def render_body(text):
    """본문 HTML과 목차(소제목 주소, 이름, Fable 구간 여부)를 돌려준다."""
    text = re.sub(r"^(?:---|<!--)\n.*?\n(?:---|-->)\n", "", text, count=1, flags=re.S)
    text = re.sub(r'<div align="center">.*?</div>', "", text, flags=re.S)
    # 머리와 옆 목차에서 따로 보여 주는 것은 본문에서 뺀다
    text = re.sub(r"> \*\*한 줄 평\*\*\n>\n(?:> .*\n)+", "", text)
    text = re.sub(r"\*\*목차\*\*\n\n(?:\d+\. .*\n)+", "", text)
    text = re.sub(r"^(\s*---\s*\n)+", "", text.lstrip())
    text = re.sub(r"(\n---\s*)+$", "\n", text.rstrip() + "\n")
    out, toc, in_fable = [], [], False
    for part in re.split(r"<!-- fable:(start|end) -->", text):
        if part == "start":
            in_fable = True
        elif part == "end":
            in_fable = False
        elif part.strip():
            chunk = re.sub(r"(\n---\s*)+$", "\n", part.rstrip() + "\n")
            rendered = render(chunk)
            for hid, name in re.findall(r'<h2 id="([^"]*)">(.*?)</h2>', rendered):
                toc.append((hid, re.sub(r"<[^>]+>", "", name), in_fable))
            out.append('<section class="fable">%s</section>' % rendered if in_fable else rendered)
    return "\n".join(out), toc


def stars(meta):
    try:
        n = max(0, min(5, int(meta.get("rating", 0))))
    except ValueError:
        n = 0
    return "★" * n + "☆" * (5 - n) if n else ""


def tags(meta):
    return [t.strip() for t in meta.get("tags", "").strip("[]").split(",") if t.strip()]


def cover(book, cls="cover"):
    color = COVERS[sum(book["slug"].encode("utf-8")) % len(COVERS)]
    return (
        '<div class="{cls}" style="--cover:{color}" aria-hidden="true">'
        '<span class="cover-title">{title}</span>'
        '<span class="cover-author">{author}</span></div>'
    ).format(cls=cls, color=color, title=e(book["title"]), author=e(book["meta"].get("author", "")))


HEAD_FONTS = """<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400..700;1,9..144,400..700&family=Noto+Serif+KR:wght@500;700;900&display=swap">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">"""

SCRIPT = """<script>
(function () {
  var bar = document.querySelector(".progress span");
  var links = [].slice.call(document.querySelectorAll(".toc a"));
  var heads = links.map(function (a) { return document.getElementById(decodeURIComponent(a.hash.slice(1))); });
  function update() {
    var doc = document.documentElement;
    var max = doc.scrollHeight - window.innerHeight;
    if (bar) bar.style.width = (max > 0 ? Math.min(100, (window.scrollY / max) * 100) : 0) + "%";
    var current = -1;
    heads.forEach(function (h, i) { if (h && h.getBoundingClientRect().top < 140) current = i; });
    links.forEach(function (a, i) { a.classList.toggle("active", i === current); });
  }
  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  update();
})();
</script>"""

MERMAID = """<script type="module">
import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";
const dark = matchMedia("(prefers-color-scheme: dark)").matches;
mermaid.initialize({ startOnLoad: true, theme: dark ? "dark" : "neutral", fontFamily: "inherit" });
</script>"""


def page(title, description, body, root, url, kind):
    return """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="{ogtype}">
<meta property="og:url" content="{url}">
<link rel="canonical" href="{url}">
{fonts}
<link rel="stylesheet" href="{root}style.css">
</head>
<body class="{kind}">
<div class="progress"><span></span></div>
<header class="site-header">
  <a class="wordmark" href="{root}">manson<em>reading</em></a>
  <nav><a href="{root}">독후감</a><a href="{root}lab/taste/">취향 검사</a><a href="{repo}">GitHub</a></nav>
</header>
{body}
<footer class="site-footer">
  <a class="wordmark" href="{root}">manson<em>reading</em></a>
  <p>{tagline}</p>
  <p class="foot-links"><a href="{root}">독후감 목록</a><a href="{repo}">GitHub 저장소</a></p>
</footer>
{script}
{mermaid}
</body>
</html>
""".format(
        title=e(title),
        desc=e(description),
        ogtype="article" if kind == "article" else "website",
        url=e(url),
        fonts=HEAD_FONTS,
        root=root,
        kind=kind,
        repo=REPO_URL,
        tagline=TAGLINE,
        body=body,
        script=SCRIPT,
        mermaid=MERMAID if 'class="mermaid"' in body else "",
    )


def activity(books):
    """독서 캘린더 자료: 날짜별 독후감 커밋 수(한국 시간)와 책을 다 읽은 날."""
    log = subprocess.run(
        ["git", "log", "--date=format-local:%Y-%m-%d", "--pretty=%ad", "--", "books"],
        cwd=str(ROOT), env=dict(os.environ, TZ="Asia/Seoul"), capture_output=True, text=True,
    )
    finished = {}
    for b in books:
        day = b["meta"].get("read", "")
        if day[:1].isdigit():
            finished.setdefault(day, []).append(b["title"])
    return {"commits": dict(Counter(log.stdout.split())), "finished": finished}


CALENDAR = """<section class="calendar">
  <h2>독서 캘린더</h2>
  <div class="cal-top">
    <dl class="stats cal-stats">
      <div><dt>기록한 날</dt><dd id="cal-days">0일</dd></div>
      <div><dt>연속 기록</dt><dd id="cal-streak">0일</dd></div>
      <div><dt>가장 긴 연속</dt><dd id="cal-best">0일</dd></div>
    </dl>
    <p class="cal-legend">적음<i class="l0"></i><i class="l1"></i><i class="l2"></i><i class="l3"></i><i class="l4"></i>많음<i class="l2 done"></i>책을 다 읽은 날</p>
  </div>
  <div class="cal-scroll"><div class="cal-frame">
    <div class="cal-months" id="cal-months"></div>
    <div class="cal-body"><div class="cal-days"><span>월</span><span>수</span><span>금</span></div><div class="cal-grid" id="cal-grid"></div></div>
  </div></div>
  <p class="cal-note">칸 하나가 하루입니다. 독후감을 쓰거나 고친 횟수만큼 색이 짙어집니다.</p>
</section>
<script type="application/json" id="cal-data">__DATA__</script>
<script>
(function () {
  var data = JSON.parse(document.getElementById("cal-data").textContent);
  var commits = data.commits, finished = data.finished, DAY = 86400000;
  function key(t) { return new Date(t).toISOString().slice(0, 10); }
  function monday(t) { var d = new Date(t).getUTCDay(); return t - ((d + 6) % 7) * DAY; }
  var today = Date.parse(key(Date.now() + 9 * 3600000));
  var days = Object.keys(commits).concat(Object.keys(finished)).sort();
  var first = days.length ? Date.parse(days[0]) : today;
  // 기록이 1년이 안 되면 시작한 주부터 앞으로 1년을, 넘으면 최근 1년을 보여 준다
  var start = Math.max(monday(first), monday(today) - 52 * 7 * DAY);
  var grid = document.getElementById("cal-grid"), months = document.getElementById("cal-months");
  var lastMonth = -1;
  for (var w = 0; w < 53; w++) {
    for (var d = 0; d < 7; d++) {
      var t = start + (w * 7 + d) * DAY, k = key(t), n = commits[k] || 0;
      var cell = document.createElement("i");
      var level = n >= 7 ? 4 : n >= 4 ? 3 : n >= 2 ? 2 : n >= 1 ? 1 : 0;
      cell.className = "l" + level + (t > today ? " future" : "") + (t === today ? " today" : "") + (finished[k] ? " done" : "");
      var tip = k + (n ? " · 기록 " + n + "회" : t > today ? "" : " · 기록 없음");
      if (finished[k]) tip += " · 완독: " + finished[k].join(", ");
      cell.title = tip;
      grid.appendChild(cell);
    }
    var m = new Date(start + w * 7 * DAY + 6 * DAY).getUTCMonth();
    var label = document.createElement("span");
    if (m !== lastMonth) { label.textContent = (m + 1) + "월"; lastMonth = m; }
    months.appendChild(label);
  }
  function has(t) { return (commits[key(t)] || 0) > 0; }
  var streak = 0, t0 = has(today) ? today : today - DAY;
  while (has(t0)) { streak++; t0 -= DAY; }
  var best = 0, run = 0, prev = null;
  Object.keys(commits).sort().forEach(function (k) {
    var t = Date.parse(k);
    run = prev !== null && t - prev === DAY ? run + 1 : 1;
    if (run > best) best = run;
    prev = t;
  });
  document.getElementById("cal-days").textContent = Object.keys(commits).length + "일";
  document.getElementById("cal-streak").textContent = streak + "일";
  document.getElementById("cal-best").textContent = best + "일";
})();
</script>"""


def about_html():
    """README의 '왜 시작했는가' 구간을 가져온다."""
    m = re.search(r"<!-- ABOUT:START -->\n(.*?)<!-- ABOUT:END -->", (ROOT / "README.md").read_text(encoding="utf-8"), re.S)
    return render(m.group(1)) if m else ""


def build():
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    shutil.copy(ROOT / "site" / "style.css", SITE / "style.css")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")

    books = []
    for path in sorted((ROOT / "books").rglob("*.md")):
        meta = read_meta(path)
        full = meta.get("title", path.stem)
        title, _, subtitle = full.partition(" - ")
        books.append({
            "path": path, "meta": meta, "full": full, "title": title, "subtitle": subtitle,
            "slug": meta.get("slug") or path.stem.replace(" ", "-"),
        })
    books.sort(key=lambda b: b["meta"].get("read", ""), reverse=True)

    urls = [SITE_URL + "/"]
    for b in books:
        meta = b["meta"]
        source = REPO_URL + "/blob/main/" + quote(b["path"].relative_to(ROOT).as_posix())
        prose, toc = render_body(b["path"].read_text(encoding="utf-8"))
        facts = [("저자", meta.get("author", "")), ("펴낸곳", meta.get("publisher", "")), ("읽은 날", meta.get("read", ""))]
        body = """<main>
<section class="hero">
  {cover}
  <div class="hero-text">
    <p class="eyebrow">독후감{rating}</p>
    <h1>{title}</h1>
    {subtitle}
    <dl class="facts">{facts}</dl>
    <p class="tags">{tags}</p>
  </div>
</section>
{oneline}
<div class="layout">
  <aside class="toc">
    <p class="toc-title">목차</p>
    <ol>{toc}</ol>
  </aside>
  <article class="prose">
{prose}
  </article>
</div>
<p class="source"><a href="{source}">이 글의 원문(Markdown) 보기</a><a href="../../">독후감 목록으로</a></p>
</main>""".format(
            cover=cover(b),
            rating=' <span class="stars">%s</span>' % stars(meta) if stars(meta) else "",
            title=e(b["title"]),
            subtitle='<p class="subtitle">%s</p>' % e(b["subtitle"]) if b["subtitle"] else "",
            facts="".join("<div><dt>%s</dt><dd>%s</dd></div>" % (k, e(v)) for k, v in facts if v),
            tags="".join("<span>%s</span>" % e(t) for t in tags(meta)),
            oneline='<blockquote class="oneline"><p>%s</p></blockquote>' % e(meta["oneline"]) if meta.get("oneline") else "",
            toc="".join(
                '<li%s><a href="#%s">%s</a></li>' % (' class="by-fable"' if fable else "", e(hid), e(name))
                for hid, name, fable in toc
            ),
            prose=prose,
            source=e(source),
        )
        url = "%s/books/%s/" % (SITE_URL, b["slug"])
        out = SITE / "books" / b["slug"]
        out.mkdir(parents=True)
        (out / "index.html").write_text(
            page("%s | %s" % (b["full"], SITE_NAME), meta.get("oneline", ""), body, "../../", url, "article"),
            encoding="utf-8",
        )
        urls.append(url)

    rows = []
    for i, b in enumerate(books):
        meta = b["meta"]
        rows.append(
            """<a class="row" href="books/{slug}/">
  <span class="row-no">{no:02d}</span>
  {cover}
  <span class="row-text">
    <span class="row-meta">{read}<span class="stars">{stars}</span></span>
    <span class="row-title">{title}</span>
    {subtitle}
    <span class="row-author">{author}</span>
    <span class="row-oneline">{oneline}</span>
  </span>
</a>""".format(
                slug=b["slug"],
                no=len(books) - i,
                cover=cover(b, "cover cover-small"),
                read=e(meta.get("read", "")),
                stars=stars(meta),
                title=e(b["title"]),
                subtitle='<span class="row-subtitle">%s</span>' % e(b["subtitle"]) if b["subtitle"] else "",
                author=e(meta.get("author", "") + " 지음") if meta.get("author") else "",
                oneline=e(meta.get("oneline", "")),
            )
        )
    done = [b for b in books if b["meta"].get("read", "")[:1].isdigit()]
    latest = done[0]["meta"].get("read", "") if done else ""
    reading = len(books) - len(done)
    index = """<main>
<section class="home-hero">
  <p class="eyebrow">독서 기록</p>
  <h1 class="wordmark">manson<em>reading</em></h1>
  <p class="lede">{tagline}</p>
  <p class="sub">{subline}</p>
  <dl class="stats"><div><dt>읽은 책</dt><dd>{n}권</dd></div>{reading}{latest}</dl>
</section>
{calendar}
<section class="shelf">
  <h2>독후감</h2>
  {rows}
</section>
<section class="lab">
  <h2>독후감에서 파생된 것</h2>
  <a class="lab-card" href="lab/taste/">
    <span class="lab-no">실험 01</span>
    <span class="lab-title">질문하지 않는 취향 검사</span>
    <span class="lab-desc">그림 서른여섯 점을 넘기기만 하면 된다. 머문 시간으로 취향을 읽어 말로 돌려주고, 그 예측이 맞았는지까지 보여 준다. 「디스킬 제너레이션」 독후감의 '취향 지성'에서 나왔다.</span>
    <span class="lab-go">해 보기 →</span>
  </a>
</section>
<section class="about">
  <h2>왜 시작했는가</h2>
  {about}
</section>
</main>""".format(
        calendar=CALENDAR.replace("__DATA__", json.dumps(activity(books), ensure_ascii=False).replace("</", "<\\/")),
        tagline=TAGLINE,
        subline=SUBLINE,
        n=len(done),
        reading="<div><dt>읽는 중</dt><dd>%d권</dd></div>" % reading if reading else "",
        latest="<div><dt>최근 기록</dt><dd>%s</dd></div>" % e(latest) if latest else "",
        about=about_html(),
        rows="\n".join(rows) or "<p>아직 올린 독후감이 없습니다.</p>",
    )
    (SITE / "index.html").write_text(
        page(SITE_NAME + " | " + TAGLINE, TAGLINE, index, "./", SITE_URL + "/", "home"), encoding="utf-8"
    )

    lab_url = SITE_URL + "/lab/taste/"
    lab_out = SITE / "lab" / "taste"
    lab_out.mkdir(parents=True)
    (lab_out / "index.html").write_text(
        page(
            "질문하지 않는 취향 검사 | " + SITE_NAME,
            "그림을 넘기기만 하면 머문 시간으로 취향을 읽어 말로 돌려주고, 그 예측이 맞았는지까지 보여 준다.",
            (ROOT / "lab" / "taste.html").read_text(encoding="utf-8"),
            "../../", lab_url, "lab",
        ),
        encoding="utf-8",
    )
    urls.append(lab_url)

    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sitemap += "".join("  <url><loc>%s</loc></url>\n" % u for u in urls) + "</urlset>\n"
    (SITE / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    print("%d권, %s 에 생성" % (len(books), SITE))


if __name__ == "__main__":
    build()
