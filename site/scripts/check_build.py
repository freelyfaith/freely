"""Verify a built Hugo site in its configured indexing mode, without network access."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
import tomllib
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

SITE = Path(__file__).resolve().parents[1]
ROOT = SITE / "public"
REPO = SITE.parent


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.images = []
        self.ids = set()
        self.meta = {}
        self.content = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if attr.get("id"):
            self.ids.add(attr["id"])
        if tag == "meta" and attr.get("name"):
            self.meta[attr["name"].lower()] = attr.get("content", "")
        if tag in ("a", "link", "img", "script"):
            link = attr.get("href") or attr.get("src")
            if link:
                self.links.append(link)
        if tag == "img":
            self.images.append(attr)

    def handle_data(self, data):
        self.content.append(data)


def require(flag, message):
    if not flag:
        raise AssertionError(message)


def audit_private_terms(denylist):
    # The optional policy is supplied privately, never part of public source/history.
    policy_path = denylist.resolve()
    require(not policy_path.is_relative_to(REPO.resolve()), "Denylist must be outside the repository")
    terms = [line.strip().casefold() for line in policy_path.read_text().splitlines() if line.strip()]
    require(terms, "Empty private-reference policy")
    # Audit candidate source trees and generated output, including file names.
    # Git history, GitHub PR conversations and other artifacts need a separate audit.
    for path in REPO.rglob("*"):
        if ".git" in path.relative_to(REPO).parts or not path.is_file():
            continue
        name = str(path.relative_to(REPO)).casefold()
        require(not any(term in name for term in terms), "Private reference in candidate file path")
        try:
            contents = path.read_text(encoding="utf-8").casefold()
        except UnicodeDecodeError:
            continue
        require(not any(term in contents for term in terms), f"Private reference in candidate file: {path.relative_to(REPO)}")
    print("Private-reference scan passed for candidate source and output; repository history is not covered.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--denylist-file", type=Path, help="Optional untracked private policy, one literal per line, outside repository")
    parser.add_argument("--require-fixture", action="store_true", help="Require dynamically linked second RFD")
    args = parser.parse_args()

    with (SITE / "hugo.toml").open("rb") as f:
        config = tomllib.load(f)
    preview = config["params"]["preview"]
    require(isinstance(preview, bool), "params.preview must be boolean")
    repository_url = config["params"]["repository"].rstrip("/")

    home_path = ROOT / "index.html"
    rfd_path = ROOT / "rfd/0001/index.html"
    diagram_rel = "/rfd/diagrams/rfd-0001-architecture.svg"
    diagram_path = ROOT / diagram_rel.lstrip("/")
    for path in (home_path, rfd_path, ROOT / "css/site.css", diagram_path):
        require(path.is_file() and path.stat().st_size, f"Missing artifact: {path}")
    require(diagram_path.read_bytes() == (REPO / "rfd/diagrams/rfd-0001-architecture.svg").read_bytes(), "Generated site altered the architecture asset")
    ns = {"s": "http://www.w3.org/2000/svg"}
    diagram = ElementTree.parse(diagram_path).getroot()
    require(diagram.tag == "{http://www.w3.org/2000/svg}svg" and diagram.get("viewBox"), "Invalid architecture SVG")
    groups = diagram.findall(".//s:g", ns)
    require(sum(g.get("class") == "node" for g in groups) == 14, "Architecture nodes missing")
    require(sum(g.get("class") == "edge" for g in groups) == 23, "Architecture relationships missing")

    pages = {p: Page(p) for p in ROOT.rglob("*.html")}
    home = pages[home_path]
    rfd = pages[rfd_path]
    home_content = " ".join(home.content)
    rfd_content = " ".join(rfd.content)
    require("Scripture," in home_content, "Landing headline missing")
    require("/rfd/0001/" in home.links, "Landing page missing RFD link")
    require("Matthew 10:8" in home_content and "BSB" in home_content, "Scripture attribution missing")
    require("An Open Architecture for Scripture Translation" in rfd_content, "RFD missing")
    require("Evidence context contract" in rfd_content, "RFD body incomplete")
    require("Tradition-specific editions" in rfd_content, "RFD body incomplete")
    require("Hebrews 1:10–12" in rfd_content, "Corrected quotation reference missing")
    require("flowchart TD" not in rfd_content, "Unrendered architecture diagram")
    require(any(i.get("src") == diagram_rel and i.get("alt") for i in rfd.images), "Architecture diagram missing accessible image")
    require(diagram_rel in rfd.links, "Full-size diagram link missing")
    require(f"{repository_url}/blob/main/rfd/0001-open-architecture-for-scripture-translation.md" in rfd.links, "RFD 0001 source link missing")

    if args.require_fixture:
        fixture_path = ROOT / "rfd/0002/index.html"
        require(fixture_path in pages, "Second RFD fixture not built")
        fixture = pages[fixture_path]
        require(f"{repository_url}/blob/main/rfd/0002-ci-fixture.md" in fixture.links, "Second RFD must link its own file")
        require(f"{repository_url}/blob/main/rfd/0001-open-architecture-for-scripture-translation.md" not in fixture.links, "Second RFD inherited first RFD's source link")
        require("Second RFD fixture" in " ".join(fixture.content), "Second RFD page is incomplete")

    for path, page in pages.items():
        directives = {v.strip().lower() for v in page.meta.get("robots", "").split(",")}
        if preview:
            require({"noindex", "nofollow"} <= directives, f"Preview indexing guard missing: {path.relative_to(ROOT)}")
        else:
            require(not ({"noindex", "nofollow", "none"} & directives), f"Preview-only directives in publication: {path.relative_to(ROOT)}")

        for link in page.links:
            u = urlsplit(link)
            if u.scheme or u.netloc:
                continue
            name = unquote(u.path)
            if not name:
                target = path
            elif name.startswith("/"):
                target = ROOT / name.lstrip("/")
            else:
                target = path.parent / name
            if target.is_dir():
                target /= "index.html"
            target = target.resolve()
            require(target.is_relative_to(ROOT.resolve()), f"Link escapes output: {link}")
            require(target.is_file(), f"Broken internal link: {path.relative_to(ROOT)} → {link}")
            fragment = unquote(u.fragment)
            if fragment and target in pages:
                require(fragment in pages[target].ids, f"Broken fragment: {path.relative_to(ROOT)} → {link}")

    if args.denylist_file:
        audit_private_terms(args.denylist_file)
    mode = "preview" if preview else "publication"
    print(f"Verified {len(pages)} HTML pages in {mode} mode: RFDs, static diagram, verse attribution, indexing directives, internal links and fragments.")


if __name__ == "__main__":
    main()
