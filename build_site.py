"""Build the approved personal-site design from archived articles and the live guide repository."""
import argparse
import hashlib
import json
import os
import shutil
import time
import re
import subprocess
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

import mistune

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--repo", type=Path, required=True)
parser.add_argument("--ref", default="HEAD")
parser.add_argument("--live", action="store_true", help="Compare with the currently deployed personal site")
args = parser.parse_args()
REPO = args.repo.resolve()
SITE = ROOT / "dist"
SITE.mkdir(exist_ok=True)
(SITE / "articles").mkdir(exist_ok=True)
(SITE / "assets").mkdir(exist_ok=True)
BASE = "https://luna3458.github.io/"
KEY = "c4697ebd133152b89cbb32177c28a042"
BEIJING = timezone(timedelta(hours=8))
for asset in ("site.css", "catalog.js", "logo.png"):
    shutil.copyfile(ROOT / asset, SITE / "assets" / asset)
key_file = ROOT / (KEY + ".txt")
if key_file.read_bytes() != KEY.encode():
    raise ValueError("Invalid IndexNow verification file")
shutil.copyfile(key_file, SITE / key_file.name)
OWNER = "Luna3458"
PROJECT = "Connectigo-VPN"
REGISTER = "https://vpn005.connectigo.net/#/register?code=vqOU3uxP"
GITHUB = "https://github.com/Luna3458"
TITLE = "Connectigo 网络连接指南"
CAT = ["全部", "网络连接排查", "设备教程", "套餐与订阅", "历史文章"]

def safe(value):
    return escape(str(value), quote=True)

def git_read(path):
    return git("show", f"{args.ref}:{path}")

def git(*params):
    return subprocess.check_output(["git", "-C", str(REPO), *params], text=True)

def first_publication(filename):
    stamps = git("log", "--diff-filter=A", "--format=%at", args.ref, "--", filename).splitlines()
    if not stamps:
        raise RuntimeError(f"Missing creation history for {filename}")
    return datetime.fromtimestamp(int(stamps[-1]), BEIJING).strftime("%Y-%m-%d")

def title_and_body(markdown):
    markdown = re.sub(r'</?(?:div|p)(?:\s+[^>]*)?>', '', markdown, flags=re.I)
    markdown = re.sub(r'<summary>(.*?)</summary>', r'### \1', markdown, flags=re.I)
    markdown = re.sub(r'<h1(?:\s+[^>]*)?>(.*?)</h1>', r'# \1', markdown, flags=re.I)
    markdown = re.sub(r'<a href="(https://[^"]+)">\s*<img[^>]*>\s*</a>', r'[访问原链接](\1)', markdown, flags=re.I)
    markdown = re.sub(r'<img\s+src="([^"]+)"[^>]*>', r'![原图](\1)', markdown, flags=re.I)
    match = re.search(r'^#\s+(.+?)\s*$', markdown, re.M)
    if not match:
        raise ValueError("Missing Markdown heading")
    title = re.sub(r'^[🚀🌍📢🎉🌕🍏✨]+\s*', '', match.group(1))
    remainder = markdown[:match.start()] + markdown[match.end():]
    # Keep the meaningful introduction around the first heading.
    return title.strip(), remainder.strip()

def summary(markdown):
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", "!", "[", "-", "*", "|", ">", "<")):
            continue
        line = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', line)
        line = re.sub(r'\*\*|__|`', '', line)
        if len(line) >= 16:
            return line[:105] + ("…" if len(line) > 105 else "")
    return "查看完整历史文章和相关资料。"

def category(repo, filename):
    if filename:
        return "套餐与订阅" if filename.startswith("monthly-data-usage") else "网络连接排查"
    if repo in ("macOS", "Android", "IOS", "Shadowrocket"):
        return "设备教程"
    if repo in ("connectigo-access-guide", "connectigo-connection-notes"):
        return "网络连接排查"
    if repo in ("Connectigo-VPN", "Connectigo", "Connectigo-VPN-Subscription", "connectigo-vpn-docs",
                "airport-subscription-guide", "clash-nodes-subscribe", "connectigo-guide",
                "connectigo-start", "connectigo-links", "jichang-tuijian", "jichangtuijian",
                "vpn-recommend-2026", "2026jichang", "2026zuiqiangjichang",
                "2026-stable-vpn-clash-nodes", "connectigo-"):
        return "套餐与订阅"
    return "历史文章"

catalog = json.loads((ROOT / "archives.json").read_text())
entries = []

def collect_entry(repo, filename, source, date, markdown):
    title, content = title_and_body(markdown)
    slug = Path(filename).stem if filename else "archive-" + repo.lower()
    entries.append(dict(repo=repo, filename=filename, title=title, content=content,
                        date=date, slug=slug, summary=summary(content), cat=category(repo, filename),
                        source=source, archived=not bool(filename)))

for row in catalog["archives"]:
    repo = urlsplit(row["url"]).path.strip("/").split("/")[1]
    # The main README stays synchronized alongside the new guides.
    markdown = git_read("README.md") if repo == PROJECT else row["markdown"]
    date = datetime.strptime(row["date"], "%Y.%m.%d").strftime("%Y-%m-%d") if row["date"] else ""
    collect_entry(repo, "", row["url"], date, markdown)

for filename in git("ls-tree", "--name-only", args.ref).splitlines():
    if not re.fullmatch(r"(?!index\.md$|readme\.md$)[a-z0-9]+(?:[-_][a-z0-9]+)*\.md", filename):
        continue
    known = catalog["guide_dates"].get(filename)
    date = datetime.strptime(known, "%Y.%m.%d").strftime("%Y-%m-%d") if known else first_publication(filename)
    collect_entry(PROJECT, filename, f"{GITHUB}/{PROJECT}/blob/main/{filename}", date, git_read(filename))

entries.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
if len(entries) < 42 or len({entry["slug"] for entry in entries}) != len(entries):
    raise ValueError("Missing or duplicate article entries")
# Reject removal of previously published routes in the later live-manifest comparison.

def path_for(entry, prefix=""):
    return prefix + "articles/" + entry["slug"] + ".html"

def header(prefix=""):
    home = prefix + "index.html"
    return f'''<header class="header"><div class="wrap header-row">
<a class="brand" href="{REGISTER}" aria-label="Connectigo 官网注册"><span class="brand-mark"><img src="{prefix}assets/logo.png" alt=""></span><span class="brand-name">Connectigo<small>NETWORK GUIDE</small></span></a>
<nav class="nav" aria-label="主导航"><a href="{home}#latest">最新教程</a><a href="{home}#library">文章库</a><a href="{home}?category=devices#library" data-filter-link="设备教程">设备教程</a><a href="{GITHUB}">GitHub ↗</a></nav>
<a class="cta" href="{REGISTER}">立即注册 <span aria-hidden="true">↗</span></a>
</div></header>'''

def footer(prefix=""):
    return f'''<footer class="footer"><div class="wrap footer-row"><span>© 2026 Connectigo · Luna3458</span><nav aria-label="页脚导航"><a href="{prefix}index.html">首页</a><a href="{GITHUB}">GitHub 主页 ↗</a><a href="{REGISTER}">Connectigo 注册 ↗</a></nav></div></footer>'''

def document(title, body, prefix="", script=False, description="Connectigo 网络连接指南和设备教程", canonical=BASE):
    js = f'<script src="{prefix}assets/catalog.js" defer></script>' if script else ""
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{safe(title)}</title><meta name="description" content="{safe(description)}">
<link rel="canonical" href="{safe(canonical)}">
<link rel="icon" href="{prefix}assets/logo.png"><link rel="stylesheet" href="{prefix}assets/site.css">{js}</head>
<body>{header(prefix)}{body}{footer(prefix)}</body></html>'''

def card(entry):
    date = entry["date"] or "公开教程"
    return f'''<a class="card" data-cat="{safe(entry['cat'])}" data-search="{safe(entry['title'] + ' ' + entry['content'])}" href="{path_for(entry)}">
<div class="card-top"><span class="category">{safe(entry['cat'])}</span><span class="date">{safe(date)}</span></div>
<h3>{safe(entry['title'])}</h3><p>{safe(entry['summary'])}</p>
<div class="card-bottom"><span>阅读文章</span><span aria-hidden="true">↗</span></div></a>'''

latest, second, third = entries[:3]
def mini(entry):
    return f'''<a class="feature-mini" href="{path_for(entry)}"><div><span class="mini-date">{safe(entry['date'])} · {safe(entry['cat'])}</span><h3>{safe(entry['title'])}</h3></div><span class="arrow" aria-hidden="true">↗</span></a>'''

filters = "".join(f'<button type="button" class="filter {"active" if i==0 else ""}" data-category="{cat}" aria-pressed="{str(i==0).lower()}">{cat}</button>' for i,cat in enumerate(CAT))
card_markup = "".join(card(e) for e in entries)
landing = f'''<main class="wrap">
<section class="hero" aria-labelledby="hero-title">
<div><div class="signal">CONNECTIGO / LUNA3458</div>
<h1 id="hero-title">网络连接指南<span>探索更好的连接方式</span></h1>
<p>网络排查、节点选择与设备配置，一站查看实用教程。</p>
<div class="hero-actions"><a class="cta" href="#library">浏览全部文章 <span>↓</span></a><a class="secondary" href="{REGISTER}">访问 Connectigo <span>↗</span></a></div></div>
<div class="orb"><div class="orb-ring"></div><a class="orb-mark" href="{REGISTER}" aria-label="点击 Logo 前往 Connectigo 注册"><img src="assets/logo.png" alt="Connectigo 蓝青信号 Logo"></a><span class="orb-label">CONNECTIGO</span></div>
</section>
<section class="meta-bar" aria-label="内容概览"><div class="stat"><strong>{len(entries):02}</strong><span>篇公开文章</span></div><div class="stat"><strong>{sum(e['cat']=="设备教程" for e in entries):02}</strong><span>篇设备教程</span></div><div class="stat"><strong>{sum(bool(e['filename']) for e in entries):02}</strong><span>篇近期专题</span></div></section>
<section class="section" id="latest"><div class="section-top"><div><h2>最新发布</h2><p>按发布时间获取近期指南与实用技巧。</p></div><a class="small-link" href="#library">全部文章 ↘</a></div>
<div class="feature-grid"><article class="feature-main"><div class="eyebrow"><span class="tag-dot"></span>{safe(latest['date'])} · {safe(latest['cat'])}</div><h3><a href="{path_for(latest)}">{safe(latest['title'])}</a></h3><p>{safe(latest['summary'])}</p><a class="read" href="{path_for(latest)}">阅读完整教程 <span>→</span></a></article><div class="feature-side">{mini(second)}{mini(third)}</div></div>
</section>
<section class="section library" id="library"><div class="section-top"><div><h2>文章库</h2><p>查找 Luna3458 在 GitHub 发布的技术内容。</p></div></div>
<div class="tools"><div class="filters" role="group" aria-label="按分类筛选">{filters}</div><label class="search"><span aria-hidden="true">⌕</span><input type="search" id="search" aria-label="搜索文章" placeholder="搜索标题或内容…"></label></div>
<p class="results" id="results">共 {len(entries)} 篇文章</p>
<div class="cards">{card_markup}</div><div class="empty" id="empty">没有找到匹配的文章，试试其他关键词。</div><div class="more-wrap"><button class="more" id="more" type="button">查看更多文章 ↓</button></div>
</section></main>'''
(SITE / "index.html").write_text(document(TITLE, landing, script=True), encoding="utf-8")

slug_by_file = {e["filename"]: e["slug"] for e in entries if e["filename"]}
class Renderer(mistune.HTMLRenderer):
    def __init__(self, entry):
        super().__init__(escape=True)
        self.entry = entry

    def link(self, text, url, title=None):
        clean = url.removeprefix("./")
        absolute = f"https://github.com/{OWNER}/{PROJECT}/blob/main/"
        if clean.startswith(absolute):
            clean = clean.removeprefix(absolute)
        if clean in slug_by_file:
            url = slug_by_file[clean] + ".html"
        elif not urlsplit(url).scheme and not url.startswith("#"):
            url = urljoin(f"{GITHUB}/{self.entry['repo']}/blob/main/", url)
        return super().link(text, url, title)

    def image(self, text, url, title=None):
        # Historical screenshots remain reachable from their original source links.
        if not urlsplit(url).scheme:
            url = urljoin(f"{GITHUB}/{self.entry['repo']}/blob/main/", url)
        return super().link("查看图片：" + (text or "原始截图"), url, title)

for e in entries:
    renderer = mistune.create_markdown(renderer=Renderer(e), plugins=["table", "strikethrough", "url"])
    rendered = renderer(e["content"])
    historic = '<div class="notice">历史发布存档。原文中的活动、价格、地址和产品资料以其发布时信息为准；请通过当前注册入口查询最新情况。</div>' if e["archived"] else ""
    date = e["date"] or "公开教程"
    page = f'''<main class="article-shell"><nav class="breadcrumb" aria-label="当前位置"><a href="../index.html">首页</a> / <a href="../index.html#library">文章库</a> / {safe(e['cat'])}</nav>
<article class="article-card"><span class="category">{safe(e['cat'])}</span><h1>{safe(e['title'])}</h1>
<div class="article-meta"><time>{safe(date)}</time><span>·</span><a class="small-link" href="{safe(e['source'])}">GitHub 原文 ↗</a></div>
{historic}<div class="article-body">{rendered}</div>
<div class="article-end"><a class="secondary" href="../index.html#library">← 返回文章库</a><a class="cta" href="{REGISTER}">立即注册 Connectigo ↗</a></div></article></main>'''
    (SITE / "articles" / (e["slug"] + ".html")).write_text(document(e["title"] + " · Connectigo",page,prefix="../",description=e["summary"],canonical=(BASE + "articles/" + e["slug"] + ".html" if e["archived"] else BASE + PROJECT + "/" + Path(e["filename"]).stem + ".html")),encoding="utf-8")
def read_previous():
    if not args.live:
        return None
    for attempt in range(3):
        try:
            request = Request(BASE + "site-manifest.json", headers={"Cache-Control": "no-cache"})
            with urlopen(request, timeout=12) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code == 404:
                try:
                    with urlopen(BASE + "sitemap.xml", timeout=12):
                        raise RuntimeError("Existing sitemap found without a personal-site manifest")
                except HTTPError as other:
                    if other.code == 404:
                        return None
                    raise
            print(f"Manifest request failed: HTTP {exc.code}")
        except (OSError, ValueError) as exc:
            print(f"Manifest request failed: {exc}")
        time.sleep(2 ** attempt)
    raise RuntimeError("Could not compare the previously published personal site")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


previous = read_previous()
articles = [{
    "title": e["title"], "date": e["date"], "category": e["cat"],
    "url": BASE + path_for(e),
    "canonical": BASE + path_for(e) if e["archived"] else BASE + PROJECT + "/" + Path(e["filename"]).stem + ".html",
    "source": e["source"]
} for e in entries]
if previous:
    missing = set(e["url"] for e in previous["articles"]) - set(e["url"] for e in articles)
    if missing:
        raise RuntimeError(f"Refusing to remove published article routes: {sorted(missing)}")

# Only unique canonical URLs on the root site. Main-repository tutorials keep their existing
# project Pages canonicals and their separate sitemap and IndexNow workflow.
canonical = {BASE: SITE / "index.html"}
canonical.update({e["url"]: SITE / e["url"].removeprefix(BASE) for e in articles if e["url"] == e["canonical"]})
old_pages = (previous or {}).get("pages", {})
pages = {}
sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
for url, path in sorted(canonical.items()):
    digest = sha(path)
    prior = old_pages.get(url, {})
    modified = prior["lastmod"] if prior.get("hash") == digest else datetime.now(timezone.utc).date().isoformat()
    pages[url] = {"hash": digest, "lastmod": modified}
    element = ET.SubElement(sitemap, "url")
    ET.SubElement(element, "loc").text = url
    ET.SubElement(element, "lastmod").text = modified
ET.indent(sitemap)
ET.ElementTree(sitemap).write(SITE / "sitemap.xml", encoding="utf-8", xml_declaration=True)
(SITE / "robots.txt").write_text(
    "User-agent: *\nAllow: /\n"
    f"Sitemap: {BASE}sitemap.xml\nSitemap: {BASE}{PROJECT}/sitemap.xml\n")
(SITE / "pages-state.json").write_text(json.dumps(pages, ensure_ascii=False, sort_keys=True, indent=2))

# Check generated local links and resource paths and root-site canonical policy.
from html.parser import HTMLParser
class LinkChecker(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.file = file
        self.canonical = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical.append(attrs["href"])
        if tag == "meta" and attrs.get("name", "").lower() == "robots":
            if any(x in attrs.get("content", "").lower() for x in ("noindex", "nofollow")):
                raise ValueError("Indexing disabled")
        for attr in ("href", "src"):
            href = urlsplit(attrs.get(attr, ""))
            if not href.scheme and not href.netloc and href.path:
                if not (self.file.parent / href.path).is_file():
                    # A link to a relative directory is fine as well.
                    if not (self.file.parent / href.path).is_dir():
                        raise ValueError(f"Broken link in {self.file}: {href.path}")
for file in SITE.rglob("*.html"):
    check = LinkChecker(file)
    check.feed(file.read_text())
    if len(check.canonical) != 1 or not check.canonical[0].startswith(BASE):
        raise ValueError(f"Invalid canonical in {file}")

manifest = {
    "source_commit": git("rev-parse", args.ref).strip(),
    "articles": articles,
    "pages": pages,
    "files": {str(f.relative_to(SITE)): sha(f) for f in sorted(SITE.rglob("*"))
              if f.is_file() and f.name != "site-manifest.json"}
}
(SITE / "site-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2))
dirty = manifest != previous
changed = sorted(url for url in old_pages.keys() | pages.keys()
                 if old_pages.get(url, {}).get("hash") != pages.get(url, {}).get("hash"))
output = ROOT / "out"
output.mkdir(exist_ok=True)
(output / "notify.json").write_text(json.dumps(dict(base=BASE, key=KEY, urls=changed)))
if os.environ.get("GITHUB_OUTPUT"):
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write(f"changed={str(dirty).lower()}\n")
print(f"Source commit: {manifest['source_commit']}; {len(articles)} articles; {len(changed)} changed canonical URLs; publish={dirty}")
