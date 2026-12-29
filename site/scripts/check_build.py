"""Verify a built Hugo site in its configured indexing mode, without network access."""
from check_agent import check_agent
import argparse
import hashlib
import re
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
    parser.add_argument("--require-fixture", action="store_true", help="Require temporary temporary RFD and ordinary page")
    args = parser.parse_args()

    with (SITE / "hugo.toml").open("rb") as f:
        config = tomllib.load(f)
    preview = config["params"]["preview"]
    require(isinstance(preview, bool), "params.preview must be boolean")
    repository_url = config["params"]["repository"].rstrip("/")

    home_path = ROOT / "index.html"
    rfd_path = ROOT / "rfd/0001/index.html"
    for path in (home_path, rfd_path, ROOT / "css/site.css"):
        require(path.is_file() and path.stat().st_size, f"Missing artifact: {path}")
    # The forward-flow views carry 18 edges. The RFD's review-flow table
    # preserves independent evidence retrieval, the three feedback relationships, and both review outcomes.
    expected = {
        "rfd-0001-architecture": {"S->I", "I->F", "F->K", "F->R", "K->R"},
        "rfd-0001-draft-review": {"F->G", "P->G", "R->G", "G->C", "C->Q", "Q->H", "H->A"},
        "rfd-0001-release": {"P->B", "F->B", "A->B", "K->B", "B->X", "X->W"},
    }
    diagram_links = []
    ns = {"s": "http://www.w3.org/2000/svg"}
    config_path = REPO / "rfd/diagrams/mermaid-config.json"
    for name, edges in expected.items():
        relative = f"/rfd/diagrams/{name}.svg"
        diagram_links.append(relative)
        path = ROOT / relative.lstrip("/")
        svg_source = REPO / f"rfd/diagrams/{name}.svg"
        mermaid_source = svg_source.with_suffix(".mmd")
        require(path.is_file() and path.stat().st_size, f"Missing diagram: {name}")
        require(path.read_bytes() == svg_source.read_bytes(), f"Hugo altered diagram: {name}")
        digest = hashlib.sha256(mermaid_source.read_bytes() + b"\0" + config_path.read_bytes()).hexdigest()
        require(f"<!-- Mermaid source+config SHA-256: {digest} -->" in path.read_text(), f"Stale diagram export: {name}; run render_diagrams.sh")
        pairs = re.findall(r"(?m)^\s*([A-Z])(?:\[.*?\]|\{.*?\})?\s*-->(?:\s*\|.*?\|)?\s*([A-Z])", mermaid_source.read_text())
        require({f"{a}->{b}" for a, b in pairs} == edges and len(pairs) == len(edges), f"Architecture edges changed: {name}")
        diagram = ElementTree.parse(path).getroot()
        require(diagram.tag == "{http://www.w3.org/2000/svg}svg" and diagram.get("viewBox"), f"Invalid architecture SVG: {name}")
        require(not diagram.findall(".//s:script", ns) and not diagram.findall(".//s:foreignObject", ns), f"Diagram is not static SVG: {name}")
        nodes = {n for e in edges for n in e.split("->")}
        rendered_nodes = [g for g in diagram.findall(".//s:g", ns) if "node" in g.get("class", "").split()]
        require(len(rendered_nodes) == len(nodes), f"Architecture nodes missing: {name}")
        rendered_edges = []
        for element in diagram.iter():
            if element.get("data-edge") == "true":
                match = re.search(r"-L_([A-Z])_([A-Z])_\d+$", element.get("id", ""))
                require(match is not None, f"Unrecognized rendered edge: {name}")
                rendered_edges.append(f"{match[1]}->{match[2]}")
        require(set(rendered_edges) == edges and len(rendered_edges) == len(edges), f"Rendered architecture relationships changed: {name}")

    pages = {p: Page(p) for p in ROOT.rglob("*.html")}
    home = pages[home_path]
    rfd = pages[rfd_path]
    home_content = " ".join(home.content)
    rfd_content = " ".join(rfd.content)
    require("Scripture," in home_content, "Landing headline missing")
    require("/rfd/0001/" in home.links, "Landing page missing RFD link")
    require("Matthew 10:8" in home_content and "BSB" in home_content, "Scripture attribution missing")
    require("An Open Architecture for Scripture Translation" in rfd_content, "RFD missing")
    require({"TableOfContents", "MobileTableOfContents"} <= rfd.ids, "Desktop or mobile contents navigation missing")
    require("Evidence context contract" in rfd_content, "RFD body incomplete")
    require("Tradition-specific editions" in rfd_content, "RFD body incomplete")
    require("Hebrews 1:10–12" in rfd_content, "Corrected quotation reference missing")
    require("flowchart TD" not in rfd_content, "Unrendered architecture diagram")
    for diagram_rel in diagram_links:
        require(any(i.get("src") == diagram_rel and i.get("alt") for i in rfd.images), f"Architecture diagram missing accessible image: {diagram_rel}")
        require(diagram_rel in rfd.links, f"Full-size diagram link missing: {diagram_rel}")
    for transition in ("Independent verifier retrieves its own evidence packet",
                       "Defect or unresolved issue can be addressed within the revision budget",
                       "No detected issue", "Needs judgment or review budget reached",
                       "Revise or reject the candidate", "Versioned rebuild of eligible derived indexes"):
        require(transition in rfd_content, f"Review/feedback relationship missing: {transition}")
    require(f"{repository_url}/blob/main/rfd/0001-open-architecture-for-scripture-translation.md" in rfd.links, "RFD 0001 source link missing")

    brief_path = ROOT / "brief/index.html"
    require(brief_path in pages, "Founding brief not built")
    brief = pages[brief_path]
    require("/brief/" in home.links, "Homepage must link the brief")
    require("/rfd/0001/" in brief.links and "/rfd/0002/" in brief.links, "Brief must link both proposals")
    require("No Freely Bible translation" in " ".join(brief.content), "Brief qualification status missing")
    require("Freely you have received; freely give." in " ".join(brief.content) and "Matthew 10:8 (BSB)" in " ".join(brief.content), "Brief Matthew 10:8 quote or attribution missing")
    require(f"{repository_url}/blob/main/site/content/brief.md" in brief.links, "Brief source link wrong")

    if args.require_fixture:
        fixture_path = ROOT / "rfd/9999/index.html"
        require(fixture_path in pages, "Temporary RFD fixture not built")
        fixture = pages[fixture_path]
        require(f"{repository_url}/blob/main/rfd/9999-ci-fixture.md" in fixture.links, "Temporary RFD must link its own file")
        require(f"{repository_url}/blob/main/rfd/0001-open-architecture-for-scripture-translation.md" not in fixture.links, "Temporary RFD inherited first RFD's source link")
        require("Temporary RFD fixture" in " ".join(fixture.content), "Temporary RFD page is incomplete")
        page_path = ROOT / "about-fixture/index.html"
        require(page_path in pages, "Ordinary page fixture not built")
        ordinary = pages[page_path]
        require(f"{repository_url}/blob/main/site/content/about-fixture.md" in ordinary.links, "Ordinary page source link wrong")
        require("Ordinary page fixture" in " ".join(ordinary.content), "Ordinary page is incomplete")
        require("Discuss the proposal" not in " ".join(ordinary.content), "Ordinary page labeled as a proposal")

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

    check_agent(ROOT, REPO, config, args.require_fixture)

    if args.denylist_file:
        audit_private_terms(args.denylist_file)
    mode = "preview" if preview else "publication"
    print(f"Verified {len(pages)} HTML pages in {mode} mode: RFDs, static diagram, verse attribution, indexing directives, internal links and fragments.")


if __name__ == "__main__":
    main()
