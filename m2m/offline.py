"""Bundle verified public tasks and archived results into one offline page."""

import base64
import json
import re
import tempfile
from functools import lru_cache
from pathlib import Path

from . import lab, paired_view, transfer_view
from .catalog import ROOT
from .dashboard import STATIC, Library, verified_image
from .evidence import panel
from .inventory import FAMILIES
from .scenes import public_suite
from .web import trajectory


def data_uri(content, mime):
    return f"data:{mime};base64," + base64.b64encode(content).decode("ascii")


@lru_cache(maxsize=6)
def module_uri(filename):
    """Preserve ES-module scope and imports in browsers that restrict file:// requests."""
    code = (STATIC / filename).read_text().replace("/icons.svg#", "#")
    code = re.sub(
        r"""(from\s+["'])\./([a-z]+\.js)(["'])""",
        lambda m: m[1] + module_uri(m[2]) + m[3],
        code,
    )
    if re.search(r"""from\s+["']\.""", code):
        raise ValueError(f"Unbundled dependency in {filename}")
    return data_uri(code.encode(), "text/javascript")


def payload(library, *, include_transfer=False, include_newwords=False, include_matched=False):
    if library.jobs is not None or library.collection is not None:
        raise ValueError("Offline export takes published snapshots only")
    if any(not public_suite(s) for s in library.suites.values()):
        raise ValueError("Only synthetic or frozen public tasks are exportable")
    data = library.refresh()
    if data["issues"]:
        raise ValueError("Invalid archive. Re-export affected runs before creating the page.")
    resources, media = {"/api/data": data}, {}
    for key, suite in library.tasks.items():
        resources["/api/tasks/" + key] = suite.detail(key)
        if suite.has_trace(key):
            resources["/api/trace/" + key] = trajectory(
                suite.video(key), suite.cases[key]["sha256"], suite.info["profile"]
            )
        media["/media/" + key] = data_uri(suite.video(key).read_bytes(), "video/mp4")
    for key in data["probes"]:
        resources["/api/probes/" + key] = panel(library, key)
    for enabled, name, available, load, resolve in (
        (
            include_transfer,
            "transfer",
            transfer_view.available,
            transfer_view.load,
            transfer_view.media,
        ),
        (include_newwords, "newwords", lab.has_words, lab.words, lab.word_media),
    ):
        if not enabled:
            continue
        if not available(library):
            raise ValueError(f"The {name} lab requires both published word splits")
        data[name] = True
        resources["/api/" + name], files = load(library)
        for key in files:
            path, sha, pen = resolve(library, key)
            media["/media/" + key] = data_uri(path.read_bytes(), "video/mp4")
            if pen:
                resources["/api/trace/" + key] = trajectory(path, sha, "kinematic-matched-v1")
    for job in data["runs"]:
        details = library.run_detail(job["id"])
        resources["/api/runs/" + job["id"]] = details
        for t in details["trials"]:
            if t.get("verified_image"):
                sha = t["metadata"]["media_sha256"]
                media["/api/input/" + sha] = data_uri(verified_image(sha), "image/png")
    if include_matched:
        if not paired_view.available(library):
            raise ValueError("Equal-frame comparison requires public word and number splits")
        data["matched"] = True
        resources["/api/matched"] = comparison = paired_view.load(library)
        for group in comparison["details"].values():
            for key, clip in group["clips"].items():
                if "/api/input/" + clip["image"] not in media:
                    raise ValueError("Missing matched tool image in offline archive")
                media["/api/samples/" + key] = data_uri(
                    paired_view.preview(library, key), "image/png"
                )
    return {"json": resources, "media": media}


def page_chunks(archive):
    """Stream the large ASCII data URIs without materializing a second copy of the page."""
    page = (STATIC / "index.html").read_text()
    icons = (
        (STATIC / "icons.svg")
        .read_text()
        .replace("<svg ", '<svg aria-hidden="true" style="position:absolute;width:0;height:0" ', 1)
    )
    mark = data_uri((STATIC / "mark.svg").read_bytes(), "image/svg+xml")
    css = (STATIC / "ui.css").read_text()
    # Keep binary content out of JSON.parse. With hundreds of videos and exact
    # model inputs, one enormous JSON string causes avoidable memory spikes.
    media = {}
    for path, uri in archive["media"].items():
        if not re.fullmatch(r"data:(?:image/png|video/mp4);base64,[a-zA-Z0-9+/]+=*", uri):
            raise ValueError(f"Expected an embedded PNG or MP4 for {path}")
        media[path] = f"m2m-content-{len(media)}"
    # Raw output may contain HTML or even a closing script tag. Escape at the HTML boundary.
    data = json.dumps(
        {"json": archive["json"], "media": media},
        ensure_ascii=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    module_uri.cache_clear()
    page = page.replace("/icons.svg#", "#").replace("/mark.svg", mark)
    page = page.replace('<link rel="stylesheet" href="/ui.css">', "<style>" + css + "</style>")
    page = page.replace('<script type="module" src="/app.js"></script>', "")
    page = page.replace("<body>", "<body>\n" + icons)
    page = page.replace(
        "<head>",
        """<head>
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; media-src data:; style-src 'unsafe-inline'; script-src data:; base-uri 'none'">""",
    )
    head, end, tail = page.partition("</body>")
    if not end:
        raise ValueError("Missing offline script insertion point")
    yield head
    for path, uri in archive["media"].items():
        yield f'<script id="{media[path]}" type="application/octet-stream">'
        yield uri
        yield "</script>\n"
    yield f'<script type="application/json" id="m2m-archive">{data}</script>\n'
    yield f'<script type="module" src="{module_uri("app.js")}"></script>\n'
    yield end + tail


def render(archive):
    return "".join(page_chunks(archive))


def write_page(archive, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "page.html"
        with stage.open("w", encoding="utf-8", newline="") as stream:
            stream.writelines(page_chunks(archive))
        stage.replace(output)


def export(
    output,
    *,
    families=None,
    open_probes=False,
    open_transfer=False,
    open_newwords=False,
    open_matched=False,
):
    if output.suffix.lower() != ".html":
        raise ValueError("Choose an .html destination")
    roots = None
    if families is not None:
        selected = set(families)
        if not selected or not selected.issubset(FAMILIES):
            raise ValueError("Choose one or more published task families")
        roots = [ROOT / family for family in FAMILIES if family in selected]
    library = Library(roots=roots, jobs=None)
    if roots and len(library.suites) != 2 * len(roots):
        raise ValueError("Both dev and test are required for each selected family")
    if sum((open_probes, open_transfer, open_newwords, open_matched)) > 1:
        raise ValueError("Choose one starting page")
    archive = payload(
        library,
        include_transfer=open_transfer,
        include_newwords=open_newwords,
        include_matched=open_matched,
    )
    if open_matched:
        archive["json"]["/api/data"]["open_matched"] = True
    if open_newwords:
        archive["json"]["/api/data"]["open_newwords"] = True
    if open_transfer:
        archive["json"]["/api/data"]["open_transfer"] = True
    if open_probes:
        data = archive["json"]["/api/data"]
        if not data["probes"]:
            raise ValueError("Opening diagnostics requires published word or number tasks")
        data["open_probes"] = True
    write_page(archive, output)
    return len(library.tasks), len(library.runs)
