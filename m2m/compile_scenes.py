"""Rebuild licensed Harbor tasks from the original public media or frozen inputs."""

import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

from .build import package
from .catalog import dump, read_index
from .scenes import BY_FAMILY, assets, scene_items


def frames_digest(folder, count):
    """Bind every original image, including order, to the released source."""
    paths = [folder / f"{i:05}.jpg" for i in range(1, count + 1)]
    if count < 2 or set(paths) != set(folder.glob("*.jpg")):
        raise ValueError(f"Missing or unexpected frame in {folder}")
    h = hashlib.sha256()
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular frame file in {folder}")
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def locate(root, asset):
    video = (root / asset["path"]).resolve()
    if not video.is_relative_to(root.resolve()):
        raise ValueError(f"Missing original source: {asset['path']}")
    if asset["dataset"] == "csl_sparse" and video.is_dir():
        digest = frames_digest(video, asset["frames"])
    elif video.is_file() and asset["dataset"] != "csl_sparse":
        with video.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    else:
        raise ValueError(f"Missing original source: {asset['path']}")
    if digest != asset["sha256"]:
        raise ValueError(f"Source checksum failed: {asset['path']}")
    return video


def filters(asset):
    family = asset["dataset"]
    if family == "csl_sparse":
        return "setsar=1,format=yuv420p", "5/2"
    if family == "csl":
        # NationalCSL-DP mixes 25p, 50p and interlaced 25 fps clips.
        # Deinterlace once per source frame and preserve each clip's cadence.
        rate = asset["fps"]
        if rate not in (25, 50):
            raise ValueError("Unexpected NationalCSL source frame rate")
        return (
            "bwdif=mode=send_frame:parity=auto:deint=interlaced,"
            "scale=640:360:flags=lanczos,setsar=1,format=yuv420p,"
            f"setpts=N/({rate}*TB),fps={rate}:round=near"
        ), rate
    fps = 25 if family == "grid" else 30
    layers = []
    if "trim" in asset:
        start, end = asset["trim"]
        layers.append(f"trim=start_frame={start}:end_frame={end}")
    if "crop" in asset:
        x, y, width, height = asset["crop"]
        layers.append(f"crop={width}:{height}:{x}:{y}")
    # Recreate a constant time base from every decoded video frame. These
    # recordings are CFR (the dictionary streams are 30000/1001 fps).
    size = {"mandarin": "480:320", "grid": "480:320", "tsl": "480:360", "gestures": "640:360"}
    layers += [
        f"scale={size[family]}:flags=lanczos",
        "setsar=1",
        "format=yuv420p",
        f"setpts=N/({fps}*TB)",
        f"fps={fps}:round=near",
    ]
    return ",".join(layers), fps


def compose(clips, target):
    inputs, layers = [], []
    for i, (asset, path) in enumerate(clips):
        inputs += ["-threads", "1"]
        if asset["dataset"] == "csl_sparse":
            inputs += ["-framerate", "5/2", "-start_number", "1"]
            path = path / "%05d.jpg"
        inputs += ["-i", str(path)]
        chain, rate = filters(asset)
        layers.append(f"[{i}:V:0]{chain}[v{i}]")
    if len(clips) > 1:
        join = "".join(f"[v{i}]" for i in range(len(clips)))
        layers.append(f"{join}concat=n={len(clips)}:v=1:a=0[video]")
    out = "[video]" if len(clips) > 1 else "[v0]"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-nostdin",
            *inputs,
            "-filter_complex_threads",
            "1",
            "-filter_complex",
            ";".join(layers),
            "-map",
            out,
            "-an",
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-c:v",
            "libx264",
            "-threads",
            "1",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-r",
            str(rate),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(target),
        ],
        check=True,
    )


def centered_motion(text, *, medians=None):
    """Enlarge and center the single row without changing stroke order."""
    from .synthetic import motion

    for (x, y), lift in motion(text, medians=medians):
        yield (320 + 2 * (x - 28 - 36 * len(text)), 180 + 2 * (y - 104)), lift


def key(row):
    return row["split"], row["pair"], row["side"], row["mode"], row["take"]


def compile_scene(family, output, *, originals=None, packaged=None):
    """Validate all sources before encoding and publish one complete family atomically."""
    if (originals is None) == (packaged is None):
        raise ValueError("Choose one media source")
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    sources = assets()
    rows = scene_items(BY_FAMILY[family])
    if originals is not None:
        selected = {clip for row in rows for clip in row["clips"]}
        paths = {k: locate(originals, sources[k]) for k in sorted(selected)}
    else:
        frozen = {
            key(row): row for split in ("dev", "test") for row in read_index(packaged / split)
        }
        if frozen.keys() != {key(row) for row in rows} or any(
            row.get("profile") != BY_FAMILY[family] for row in frozen.values()
        ):
            raise ValueError(f"Expected the complete {family} release as packaged input")
    output.parent.mkdir(exist_ok=True, parents=True)
    digests = set()
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp)
        video = stage / "input.mp4"
        records = []
        for row in rows:
            if packaged is not None:
                existing = frozen[key(row)]
                src = packaged / row["split"] / existing["name"] / "environment/input.mp4"
                with src.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                if digest != existing["sha256"]:
                    raise ValueError(f"Packaged video checksum failed: {existing['name']}")
                shutil.copyfile(src, video)
            elif row["mode"] == "write":
                from .synthetic import render

                render(row["text"], video, trajectory=centered_motion(row["text"]))
            else:
                compose([(sources[k], paths[k]) for k in row["clips"]], video)
            record = package(row, video, stage)
            if packaged is not None and record != existing:
                raise ValueError(f"Changed frozen video or metadata for {key(row)}")
            if record["sha256"] in digests:
                raise ValueError(f"Duplicate media for {key(row)}")
            digests.add(record["sha256"])
            records.append(record)
        for split in ("dev", "test"):
            subset = sorted((r for r in records if r["split"] == split), key=lambda r: r["name"])
            dump(stage / split / "index.jsonl", subset)
            read_index(stage / split)
        stage.rename(output)
    return len(records)
