"""Validate agent discovery, canonical representations, and crawl policy."""
from html.parser import HTMLParser
from pathlib import Path
import hashlib
import json
import re
from urllib.parse import urljoin, urlsplit, unquote
from xml.etree import ElementTree


def require(flag, message):
    if not flag:
        raise AssertionError(message)


class Head(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.structured = []
        self.script_types = []
        self._json = None
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link":
            self.links.append(attrs)
        if tag == "script":
            self.script_types.append(attrs.get("type"))
            if attrs.get("type") == "application/ld+json":
                self._json = []

    def handle_data(self, data):
        if self._json is not None:
            self._json.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._json is not None:
            self.structured.append(json.loads("".join(self._json)))
            self._json = None


def check_agent(root, repo, config, require_fixture=False):
    origin = config["baseURL"].rstrip("/") + "/"
    preview = config["params"]["preview"]
    repository = config["params"]["repository"].rstrip("/")
    base = urlsplit(origin)

    def url(path):
        return urljoin(origin, path)

    def asset(address):
        parsed = urlsplit(address)
        require((parsed.scheme, parsed.netloc) == (base.scheme, base.netloc), f"Wrong site origin: {address}")
        path = (root / unquote(parsed.path).lstrip("/")).resolve()
        require(path.is_relative_to(root.resolve()), f"Asset escapes output: {address}")
        if path.is_dir():
            path /= "index.html"
        require(path.is_file(), f"Missing linked agent asset: {address}")
        return path

    llms = asset(url("llms.txt")).read_text(encoding="utf-8")
    full = asset(url("llms-full.txt")).read_text(encoding="utf-8")
    require(llms.startswith("# Freely\n\n> "), "llms.txt needs an H1 and blockquote overview")
    require(full.startswith("# Freely\n\n> "), "Full context overview missing")
    require("No qualified Bible translation" in llms and "not a current grant of rights" in llms, "Agent context overstates project status or rights")
    require(("Site state: private preview" in llms) == preview, "Incorrect preview status in agent discovery")
    require(("Site state: private preview" in full) == preview, "Incorrect preview status in full context")
    require(len(llms.splitlines()) < 100, "Discovery index should remain concise")
    for target in re.findall(r"\]\((https?://[^)]+)\)", llms):
        p = urlsplit(target)
        if p.netloc == base.netloc:
            asset(target)

    catalog_path = asset(url("index.json"))
    catalog = json.loads(catalog_path.read_text())
    require(catalog["schema_version"] == 1 and catalog["kind"] == "freely_proposal_catalog", "Catalog format missing")
    require(catalog["site_preview"] is preview, "Catalog preview flag disagrees with build")
    require(catalog["qualified_editions"] == [] and catalog["project_status"] == "founding_proposal", "Catalog claims unqualified editions")
    require(catalog["license_granted_by_catalog"] is False, "Catalog must not grant rights")
    require(catalog["links"]["canonical_url"] == origin, "Catalog canonical origin wrong")
    records = catalog["proposals"]

    # Match every actual RFD source, rather than maintaining a second list.
    sources = {}
    for source in sorted((repo / "rfd").rglob("*.md")):
        text = source.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            continue
        before, front, body = text.split("---", 2)
        match = re.search(r'(?m)^rfd:\s*["\']?(\d+)["\']?\s*$', front)
        if match:
            require(match[1] not in sources, f"Duplicate RFD identifier: {match[1]}")
            sources[match[1]] = (source, front, body.strip())
    require(len(records) == len(sources), "Catalog omits or duplicates an RFD")
    require([record["rfd"] for record in records] == sorted(sources), "Catalog RFD identifiers or order differ from source")
    if require_fixture:
        require("9999" in sources, "Temporary RFD discovery fixture missing")

    for record in records:
        ident = record["rfd"]
        source, front, body = sources[ident]
        for key in ("title", "status", "revision"):
            match = re.search(rf"(?m)^{key}:\s*(.+)$", front)
            require(match and record[key] == match[1].strip().strip('"\''), f"{ident} metadata mismatch: {key}")
        require(record["source_url"] == f"{repository}/blob/main/{source.relative_to(repo).as_posix()}", f"{ident} source URL wrong")
        require(record["kind"] == "request_for_discussion", f"{ident} document kind wrong")
        canonical = record["canonical_url"]
        md = record["markdown_url"]
        metadata = record["metadata_url"]
        html_path = asset(canonical)
        markdown_path = asset(md)
        metadata_path = asset(metadata)
        require(md == canonical + "index.md" and metadata == canonical + "index.json", f"{ident} alternate URL mismatch")
        raw = markdown_path.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == record["markdown_sha256"], f"{ident} Markdown digest mismatch")
        markdown = raw.decode("utf-8")
        require(markdown.startswith("---\n") and "\n---\n\n" in markdown, f"{ident} transport metadata missing")
        _, markdown_body = markdown.split("\n---\n\n", 1)
        expected_body = body.replace("](diagrams/", f"]({url('rfd/diagrams/')}")
        require(markdown_body.strip() == expected_body, f"{ident} Markdown content differs from RFD source")
        require(f'kind: "request_for_discussion"' in markdown and f"site_preview: {str(preview).lower()}" in markdown and canonical in markdown, f"{ident} transport metadata wrong")
        for diagram in re.findall(r'!\[[^\]]*\]\(([^)]+)\)', markdown):
            if urlsplit(diagram).netloc == base.netloc:
                asset(diagram)
        require(md in llms, f"{ident} missing from llms.txt")
        require(markdown.rstrip() in full, f"{ident} missing or truncated in llms-full.txt")
        meta = json.loads(metadata_path.read_text())
        require(meta["schema_version"] == 1 and meta["site_preview"] is preview, f"{ident} metadata envelope wrong")
        require(meta["license_granted_by_metadata"] is False, f"{ident} metadata must not claim license grants")
        require(all(meta[key] == value for key, value in record.items()), f"{ident} catalog and per-page metadata disagree")

        head = Head(html_path)
        require({"rel":"alternate", "type":"text/markdown", "href":md} in [{k:v for k,v in link.items() if k in ("rel","type","href")} for link in head.links], f"{ident} HTML Markdown discovery missing")
        require(any(l.get("rel") == "alternate" and l.get("type") == "application/json" and l.get("href") == metadata for l in head.links), f"{ident} HTML JSON discovery missing")
        canonicals = [l["href"] for l in head.links if l.get("rel") == "canonical"]
        require(canonicals == ([] if preview else [canonical]), f"{ident} canonical link incorrect")
        if preview:
            require(not head.structured, f"{ident} preview advertises structured data")
        else:
            require(len(head.structured) == 1, f"{ident} JSON-LD missing or duplicated")
            doc = head.structured[0]
            require(doc["@type"] == "TechArticle" and doc["url"] == canonical and doc["version"] == record["revision"] and doc["creativeWorkStatus"] == record["status"], f"{ident} JSON-LD disagreement")
            require("license" not in doc and "datePublished" not in doc, f"{ident} JSON-LD implies rights or release")
        require(all(t == "application/ld+json" for t in head.script_types), "Agent metadata introduced executable script")

    brief_url = url("brief/")
    brief = json.loads(asset(brief_url + "index.json").read_text())
    brief_md = asset(brief_url + "index.md").read_bytes()
    require(brief["kind"] == "page" and not {"rfd", "status", "revision"} & brief.keys(), "Brief mislabeled as RFD")
    require(brief["markdown_sha256"] == hashlib.sha256(brief_md).hexdigest(), "Brief Markdown digest mismatch")
    require(brief_url + "index.md" in llms, "Brief missing from agent index")
    require(all(p["canonical_url"] != brief_url for p in records) and brief_url not in full, "Brief duplicated in RFD-only catalog/full context")

    if require_fixture:
        # A non-RFD page has working alternate representations but must not be
        # presented as a Discussion-stage proposal or enter the proposal catalog.
        canonical = url("about-fixture/")
        md = canonical + "index.md"
        metadata = canonical + "index.json"
        source = repo / "site/content/about-fixture.md"
        raw = asset(md).read_bytes()
        page_text = raw.decode("utf-8")
        _, transport, body = page_text.split("---", 2)
        source_body = source.read_text(encoding="utf-8").split("---", 2)[2]
        page = json.loads(asset(metadata).read_text())
        require(page["kind"] == "page" and page["title"] == "Ordinary page fixture", "Ordinary page misclassified")
        require(page["schema_version"] == 1 and page["site_preview"] is preview and page["license_granted_by_metadata"] is False, "Ordinary page metadata envelope wrong")
        require(not {"rfd", "status", "revision"} & page.keys(), "Ordinary page inherited RFD metadata")
        require(page["canonical_url"] == canonical and page["markdown_url"] == md and page["metadata_url"] == metadata, "Ordinary page alternate URL mismatch")
        require(page["source_url"] == f"{repository}/blob/main/site/content/about-fixture.md", "Ordinary page source URL wrong")
        require(page["markdown_sha256"] == hashlib.sha256(raw).hexdigest(), "Ordinary page Markdown digest mismatch")
        require('kind: "page"' in transport and not re.search(r"(?m)^(rfd|status|revision):", transport), "Ordinary Markdown transport mislabeled")
        require(f"site_preview: {str(preview).lower()}" in transport and canonical in transport and body.strip() == source_body.strip(), "Ordinary Markdown body or transport differs")
        require(all(p["canonical_url"] != canonical for p in records) and canonical not in llms and canonical not in full, "Ordinary page included in RFD-only discovery")
        head = Head(asset(canonical))
        require(any(l.get("rel") == "alternate" and l.get("type") == "text/markdown" and l.get("href") == md for l in head.links), "Ordinary page Markdown discovery missing")
        require(any(l.get("rel") == "alternate" and l.get("type") == "application/json" and l.get("href") == metadata for l in head.links), "Ordinary page JSON discovery missing")
        require([l["href"] for l in head.links if l.get("rel") == "canonical"] == ([] if preview else [canonical]), "Ordinary page canonical link wrong")
        if preview:
            require(not head.structured, "Ordinary preview page advertises structured data")
        else:
            require(len(head.structured) == 1 and head.structured[0]["@type"] == "WebPage" and head.structured[0]["url"] == canonical, "Ordinary page JSON-LD mislabeled")
            require(not {"version", "creativeWorkStatus", "identifier", "license", "datePublished"} & head.structured[0].keys(), "Ordinary page JSON-LD includes proposal or release claims")
        require(all(t == "application/ld+json" for t in head.script_types), "Ordinary page introduced executable script")

    home = Head(asset(origin))
    require(any(l.get("rel") == "alternate" and l.get("href") == url("llms.txt") for l in home.links), "Homepage llms.txt discovery missing")
    require(any(l.get("rel") == "alternate" and l.get("type") == "application/json" and l.get("href") == url("index.json") for l in home.links), "Homepage catalog discovery missing")
    if preview:
        require(not home.structured and not any(l.get("rel") == "canonical" for l in home.links), "Preview homepage advertises indexing")
    else:
        require(len(home.structured) == 1 and home.structured[0]["@type"] == "WebSite" and home.structured[0]["url"] == origin, "Homepage JSON-LD invalid")
        require(any(l.get("rel") == "canonical" and l.get("href") == origin for l in home.links), "Homepage canonical link missing")

    robots = asset(url("robots.txt")).read_text()
    require("User-agent: *" in robots, "Robot user-agent missing")
    sitemap = ElementTree.parse(asset(url("sitemap.xml"))).getroot()
    locs = {loc.text for loc in sitemap.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
    if preview:
        require("Disallow: /" in robots and "Sitemap:" not in robots and not locs, "Preview advertises crawler URLs")
    else:
        require("Allow: /" in robots and "Disallow: /" not in robots and f"Sitemap: {url('sitemap.xml')}" in robots, "Publication crawl policy wrong")
        require({origin, *(record["canonical_url"] for record in records)} <= locs, "Public sitemap missing canonical pages")
        if require_fixture:
            require(url("about-fixture/") in locs, "Public sitemap missing ordinary page")
        for address in locs:
            require(asset(address).suffix == ".html", f"Sitemap includes non-HTML output: {address}")
    print(f"Agent discovery passed for {len(records)} RFD(s){' and an ordinary page' if require_fixture else ''}, including full Markdown equivalence, JSON checksums, and {'preview' if preview else 'publication'} crawl policy.")
