"""Smoke test a generated preview without network access."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

root = Path(__file__).resolve().parents[1] / "public"

class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.ids = set()
        self.meta = {}
        self.content = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if attr.get("id"):
            self.ids.add(attr["id"])
        if tag == "meta" and attr.get("name"):
            self.meta[attr["name"]] = attr.get("content", "")
        if tag in ("a", "link", "img", "script"):
            link = attr.get("href") or attr.get("src")
            if link:
                self.links.append(link)

    def handle_data(self, data):
        self.content.append(data)

def require(flag, message):
    if not flag:
        raise AssertionError(message)

home_path = root / "index.html"
rfd_path = root / "rfd/0001/index.html"
for path in (home_path, rfd_path, root / "css/site.css"):
    require(path.is_file() and path.stat().st_size, f"Missing artifact: {path}")

pages = {p: Page(p) for p in root.rglob("*.html")}
home = pages[home_path]
rfd = pages[rfd_path]
require("Scripture," in " ".join(home.content), "Landing headline missing")
require("/rfd/0001/" in home.links, "Landing page missing RFD link")
require("An Open Architecture for Scripture Translation" in " ".join(rfd.content), "RFD missing")
require("Evidence context contract" in " ".join(rfd.content), "RFD body incomplete")
require("Tradition-specific editions" in " ".join(rfd.content), "RFD body incomplete")
require("noindex" in home.meta.get("robots", "") and "noindex" in rfd.meta.get("robots", ""), "Preview indexing guard missing")
for path, page in pages.items():
    html = path.read_text(encoding="utf-8").lower()
    require("withvectors/thatsermon" not in html and "freely-internal-charter" not in html, f"Private content reference: {path}")
    for link in page.links:
        u = urlsplit(link)
        if u.scheme or u.netloc:
            continue
        name = unquote(u.path)
        if not name:
            target = path
        elif name.startswith("/"):
            target = root / name.lstrip("/")
        else:
            target = path.parent / name
        if target.is_dir():
            target /= "index.html"
        target = target.resolve()
        require(target.is_relative_to(root.resolve()), f"Link escapes output: {link}")
        require(target.is_file(), f"Broken internal link: {path.relative_to(root)} → {link}")
        fragment = unquote(u.fragment)
        if fragment and target in pages:
            require(fragment in pages[target].ids, f"Broken fragment: {path.relative_to(root)} → {link}")

print(f"Verified {len(pages)} HTML pages: RFD body, preview guard, internal links and fragments.")
