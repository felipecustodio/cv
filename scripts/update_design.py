import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import uuid
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

REPOSITORY = "felipecustodio/design-system"
MAX_ENTRIES = 512
MAX_BYTES = 20 * 1024 * 1024
MAX_ARCHIVE = MAX_BYTES + 1024 * 1024
LOCK = "design.lock.json"
MANIFEST = "design.manifest.json"
JOURNAL = ".design-update"
CORE = {"base.css", "components.css", "tokens.css", "theme.js"}
RESOURCES = {"fonts": ".woff2", "icons": ".svg", "licenses": ".txt"}
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
DEVICE = re.compile(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", re.IGNORECASE)


@dataclass
class Package:
    manifest: dict
    original: bytes
    files: dict[str, bytes]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _unique(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        _require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _json(data: bytes) -> dict:
    result = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    _require(isinstance(result, dict), "Expected a JSON object")
    return result


def _schema(value: dict, keys: set[str]) -> None:
    _require(value.keys() == keys | {"schemaVersion"}, "Unexpected or missing fields")
    _require(type(value["schemaVersion"]) is int and value["schemaVersion"] == 1, "Invalid schema")


def _digest(value: str, length: int = 64) -> str:
    _require(isinstance(value, str) and len(value) == length and len(set(value)) > 1
             and re.fullmatch("[a-f0-9]+", value) is not None, f"Invalid {length}-digit SHA")
    return value


def _positive(value: int, field: str) -> int:
    _require(type(value) is int and value > 0, f"Invalid {field}")
    return value


def asset_name(tag: str) -> str:
    _require(isinstance(tag, str) and tag.startswith("v") and VERSION.fullmatch(tag[1:]) is not None,
             "Use an exact release tag such as v1.0.0")
    return f"design-system-{tag}.zip"


def _safe_path(name: str) -> None:
    _require(isinstance(name, str), "Invalid path")
    if name in CORE:
        return
    folder, _, file = name.partition("/")
    _require(folder in RESOURCES and file.endswith(RESOURCES[folder])
             and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,199}", file) is not None
             and not DEVICE.fullmatch(file.split(".")[0]), f"Unsafe package path: {name!r}")


def validate_manifest(manifest: dict) -> None:
    _schema(manifest, {"version", "sourceCommit", "files"})
    _require(isinstance(manifest["version"], str) and VERSION.fullmatch(manifest["version"]) is not None,
             "Invalid manifest version")
    _digest(manifest["sourceCommit"], 40)
    files = manifest["files"]
    _require(isinstance(files, list) and len(files) < MAX_ENTRIES, "Invalid manifest file count")
    seen = set()
    total = 0
    for item in files:
        _require(isinstance(item, dict) and item.keys() == {"path", "bytes", "sha256"},
                 "Invalid manifest file record")
        path = item["path"]
        _safe_path(path)
        _require(path.lower() not in seen, f"Duplicate manifest path: {path}")
        seen.add(path.lower())
        total += _positive(item["bytes"], "file size")
        _digest(item["sha256"])
    _require(total <= MAX_BYTES, "Package exceeds 20 MiB")
    _require({name.split("/")[0] for name in seen} == CORE | RESOURCES.keys(),
             "Missing runtime files or resources")


def _exists(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    _require(not stat.S_ISLNK(info.st_mode) and not (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ), f"Links and reparse points are not allowed: {path}")
    return True


def _regular_file(path: Path, limit: int) -> None:
    _require(_exists(path) and path.is_file(), f"Expected a regular file: {path}")
    _require(path.stat().st_size <= limit, f"File exceeds size limit: {path}")


def _read(path: Path, limit: int) -> bytes:
    _regular_file(path, limit)
    return path.read_bytes()


def _check_file(record: dict, data: bytes) -> None:
    _require(len(data) == record["bytes"] and sha256(data).hexdigest() == record["sha256"],
             f"Size or SHA-256 mismatch: {record['path']}")


def _index(bundle: zipfile.ZipFile) -> set[str]:
    entries = bundle.infolist()
    _require(len(entries) <= MAX_ENTRIES and not bundle.comment, "Invalid ZIP index")
    seen = set()
    size = 0
    for entry in entries:
        name = entry.filename
        if name != "manifest.json":
            _safe_path(name)
        _require(entry.orig_filename == name and name.lower() not in seen,
                 f"Duplicate or malformed ZIP entry: {entry.orig_filename!r}")
        seen.add(name.lower())
        mode = entry.external_attr >> 16
        _require(stat.S_IFMT(mode) in (0, stat.S_IFREG) and not entry.external_attr & 0x410
                 and not entry.extra and not entry.comment and not entry.flag_bits & ~0x800,
                 f"Invalid ZIP entry type or flags: {name}")
        _require(entry.compress_type == zipfile.ZIP_STORED and entry.compress_size == entry.file_size,
                 f"Expected an uncompressed ZIP entry: {name}")
        size += entry.file_size
        _require(size <= MAX_BYTES, "ZIP exceeds 20 MiB")
    _require("manifest.json" in seen, "Missing manifest.json")
    return set(bundle.namelist())


def _package(archive: Path, digest: str) -> Package:
    _regular_file(archive, MAX_ARCHIVE)
    try:
        with archive.open("rb") as stream:
            checksum = sha256()
            for block in iter(lambda: stream.read(65536), b""):
                checksum.update(block)
            _require(checksum.hexdigest() == _digest(digest), "ZIP SHA-256 mismatch")
            with zipfile.ZipFile(stream) as bundle:
                paths = _index(bundle)
                original = bundle.read("manifest.json")
                manifest = _json(original)
                validate_manifest(manifest)
                _require(paths == {row["path"] for row in manifest["files"]} | {"manifest.json"},
                         "ZIP entries do not match the manifest")
                files = {}
                for row in manifest["files"]:
                    data = bundle.read(row["path"])
                    _check_file(row, data)
                    files[row["path"]] = data
                return Package(manifest, original, files)
    except zipfile.BadZipFile as error:
        raise ValueError(f"Invalid ZIP: {error}") from error


def _checksum(data: bytes, name: str) -> str:
    digest, separator, filename = data.partition(b"  ")
    _require(separator == b"  " and filename == f"{name}\n".encode(), "Invalid SHA256SUMS")
    return _digest(digest.decode("ascii"))


def read_candidate(archive: Path, manifest: Path, checksums: Path) -> Package:
    digest = _checksum(_read(checksums, 1024), archive.name)
    package = _package(archive, digest)
    _require(archive.name == asset_name(f"v{package.manifest['version']}"), "Wrong ZIP name")
    _require(_read(manifest, MAX_BYTES) == package.original, "External manifest mismatch")
    return package


def vendor_dir(root: Path) -> str:
    return "static/assets/design-system" if (root / "hugo.toml").is_file() else "assets/design-system"


def _targets(root: Path) -> tuple[Path, Path, Path]:
    _require(_exists(root) and root.is_dir(), "Missing project root")
    vendor = root
    for part in vendor_dir(root).split("/"):
        vendor /= part
        if _exists(vendor):
            _require(vendor.is_dir(), f"Expected a directory: {vendor}")
    paths = vendor, root / MANIFEST, root / LOCK
    for path in paths[1:]:
        if _exists(path):
            _require(path.is_file(), f"Expected a regular file: {path}")
    return paths


def _write_vendor(vendor: Path, package: Package) -> None:
    vendor.mkdir(parents=True)
    for folder in RESOURCES:
        (vendor / folder).mkdir()
    for name, data in package.files.items():
        (vendor / name).write_bytes(data)


def mount_candidate(archive: Path, manifest: Path, checksums: Path, sandbox: Path) -> dict:
    package = read_candidate(archive, manifest, checksums)
    targets = _targets(sandbox)
    _require(not any(_exists(path) for path in (*targets, sandbox / JOURNAL)),
             "Use an empty design destination in the sandbox")
    _write_vendor(targets[0], package)
    return package.manifest


def _lock(lock: dict, root: Path) -> None:
    _schema(lock, {"repository", "tag", "sourceCommit", "assetId", "assetName", "assetSha256",
                   "manifestSha256", "vendorDir"})
    _require(lock["repository"] == REPOSITORY, "Unexpected repository")
    _require(lock["vendorDir"] == vendor_dir(root), "Unexpected vendor directory")
    _require(lock["assetName"] == asset_name(lock["tag"]), "Unexpected release asset")
    _positive(lock["assetId"], "asset ID")
    _digest(lock["sourceCommit"], 40)
    _digest(lock["assetSha256"])
    _digest(lock["manifestSha256"])


def _identity(lock: dict, manifest: dict, original: bytes) -> None:
    _require(lock["tag"] == f"v{manifest['version']}" and lock["sourceCommit"] == manifest["sourceCommit"],
             "Manifest version or commit mismatch")
    _require(lock["manifestSha256"] == sha256(original).hexdigest(), "Manifest SHA-256 mismatch")


def _installed(root: Path) -> dict:
    vendor, metadata, control = _targets(root)
    lock = _json(_read(control, 4096))
    _lock(lock, root)
    original = _read(metadata, MAX_BYTES)
    manifest = _json(original)
    validate_manifest(manifest)
    _identity(lock, manifest, original)
    expected = {row["path"] for row in manifest["files"]} | RESOURCES.keys()
    for folder in (vendor, *(vendor / name for name in RESOURCES)):
        _require(_exists(folder) and folder.is_dir(), f"Missing vendor directory: {folder}")
        for child in folder.iterdir():
            relative = child.relative_to(vendor).as_posix()
            _require(_exists(child) and relative in expected, f"Unexpected vendor entry: {relative}")
            expected.remove(relative)
    _require(not expected, f"Missing vendor entries: {sorted(expected)}")
    for row in manifest["files"]:
        _check_file(row, _read(vendor / row["path"], row["bytes"]))
    return lock


def verify_installed(root: Path) -> dict:
    _require(not _exists(root / JOURNAL), "Run update_design.py --verify to recover the installation")
    return _installed(root)


def _gh(endpoint: str, output=None) -> dict | None:
    command = ["gh", "api", "--hostname", "github.com", f"repos/{REPOSITORY}/{endpoint}"]
    if output is not None:
        command += ["--header", "Accept: application/octet-stream"]
    result = subprocess.run(command, stdout=output or subprocess.PIPE, stderr=subprocess.PIPE)
    _require(result.returncode == 0, "GitHub request failed. Check gh access to the design system")
    if output is None:
        return _json(result.stdout)


def _tag_commit(tag: str) -> str:
    ref = _gh(f"git/ref/tags/{tag}")
    _require(ref.get("ref") == f"refs/tags/{tag}", "Unexpected GitHub tag")
    target = ref.get("object")
    if isinstance(target, dict) and target.get("type") == "tag":
        sha = _digest(target.get("sha"), 40)
        annotated = _gh(f"git/tags/{sha}")
        _require(annotated.get("sha") == sha and annotated.get("tag") == tag, "Wrong annotated tag")
        target = annotated.get("object")
    _require(isinstance(target, dict) and target.get("type") == "commit", "Tag does not name a commit")
    return _digest(target.get("sha"), 40)


def _download(release: dict, path: Path, limit: int) -> dict:
    assets = release.get("assets")
    _require(isinstance(assets, list), "Missing GitHub assets")
    matches = [asset for asset in assets if isinstance(asset, dict) and asset.get("name") == path.name]
    _require(len(matches) == 1, f"Expected one release asset: {path.name}")
    asset = matches[0]
    asset_id = _positive(asset.get("id"), "GitHub asset ID")
    endpoint = f"releases/assets/{asset_id}"
    _require(asset.get("url") == f"https://api.github.com/repos/{REPOSITORY}/{endpoint}"
             and asset.get("state") == "uploaded", "Unexpected GitHub asset")
    size = _positive(asset.get("size"), "GitHub asset size")
    _require(size <= limit, "GitHub asset exceeds the size limit")
    with path.open("xb") as output:
        _gh(endpoint, output)
    _require(path.stat().st_size == size, "Downloaded size mismatch")
    return asset


def _remote(tag: str, root: Path) -> tuple[Package, dict]:
    name = asset_name(tag)
    release = _gh(f"releases/tags/{tag}")
    release_id = _positive(release.get("id"), "GitHub release ID")
    _require(release.get("url") == f"https://api.github.com/repos/{REPOSITORY}/releases/{release_id}"
             and release.get("tag_name") == tag and release.get("draft") is False
             and release.get("prerelease") is False and bool(release.get("published_at")),
             "Expected a published release from the design system repository")
    commit = _tag_commit(tag)
    with tempfile.TemporaryDirectory() as work:
        sums = Path(work) / "SHA256SUMS"
        archive = Path(work) / name
        checksum_asset = _download(release, sums, 1024)
        data = sums.read_bytes()
        _require(checksum_asset.get("digest") == f"sha256:{sha256(data).hexdigest()}",
                 "GitHub checksum asset SHA-256 mismatch")
        digest = _checksum(data, name)
        asset = _download(release, archive, MAX_ARCHIVE)
        _require(asset.get("digest") == f"sha256:{digest}", "GitHub ZIP SHA-256 mismatch")
        _require(asset["id"] != checksum_asset["id"], "Duplicate GitHub asset ID")
        package = _package(archive, digest)
    lock = {
        "schemaVersion": 1, "repository": REPOSITORY, "tag": tag, "sourceCommit": commit,
        "assetId": asset["id"], "assetName": name, "assetSha256": digest,
        "manifestSha256": sha256(package.original).hexdigest(), "vendorDir": vendor_dir(root),
    }
    _identity(lock, package.manifest, package.original)
    return package, lock


def _paths(root: Path, token: str) -> list[tuple[Path, Path, Path]]:
    return [(path, path.with_name(f".{path.name}.{token}.new"), path.with_name(f".{path.name}.{token}.old"))
            for path in _targets(root)]


def _recover(root: Path) -> None:
    journal = root / JOURNAL
    if not _exists(journal):
        return
    entries = list(journal.iterdir())
    if not entries:
        journal.rmdir()
        return
    _require(len(entries) == 1, "Invalid design update journal")
    marker = entries[0]
    match = re.fullmatch(r"(install|replace|done)-(static|assets)-([a-f0-9]{32})", marker.name)
    _require(match is not None and _exists(marker) and marker.is_file(), "Invalid transaction marker")
    action, parent, token = match.groups()
    _require(vendor_dir(root).startswith(parent + "/"), "Project layout changed during update")
    paths = _paths(root, token)
    if action != "done":
        for live, new, old in reversed(paths):
            if not _exists(old):
                continue
            if _exists(live):
                _require(not _exists(new), "Conflicting transaction files")
                live.replace(new)
            if action == "replace":
                old.replace(live)
        marker = marker.replace(journal / f"done-{parent}-{token}")
    for _, new, old in paths:
        for path in (new, old):
            if _exists(path):
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
    marker.unlink()
    journal.rmdir()


def _install(root: Path, package: Package, lock: dict, replace: bool) -> None:
    token = uuid.uuid4().hex
    paths = _paths(root, token)
    journal = root / JOURNAL
    journal.mkdir()
    action = "replace" if replace else "install"
    suffix = f"{vendor_dir(root).split('/')[0]}-{token}"
    marker = journal / f"{action}-{suffix}"
    try:
        marker.touch(exist_ok=False)
        _write_vendor(paths[0][1], package)
        paths[1][1].write_bytes(package.original)
        paths[2][1].write_bytes((json.dumps(lock, sort_keys=True, indent=2) + "\n").encode())
        for live, new, old in paths:
            if replace:
                live.replace(old)
            else:
                # An empty backup marks an absent target before its first rename.
                old.touch(exist_ok=False)
            new.replace(live)
        _installed(root)
        marker.replace(journal / f"done-{suffix}")
    except Exception:
        _recover(root)
        raise
    _recover(root)


@contextmanager
def _exclusive():
    # Lock beyond EOF so other processes can still read the updater on Windows.
    with Path(__file__).open("rb") as file:
        if os.name == "nt":
            import msvcrt
            file.seek(1 << 30)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _update(root: Path, args: argparse.Namespace) -> dict:
    _recover(root)
    if args.verify:
        return verify_installed(root)
    asset_name(args.tag)
    previous = verify_installed(root) if any(_exists(path) for path in _targets(root)) else None
    if previous:
        current = tuple(map(int, previous["tag"][1:].split(".")))
        requested = tuple(map(int, args.tag[1:].split(".")))
        _require(requested >= current or args.rollback, "Use --rollback to install an older release")
    if args.archive:
        lock = _json(_read(args.lock, 4096))
        _lock(lock, root)
        _require(lock["tag"] == args.tag and lock["assetSha256"] == args.sha256,
                 "Expected tag or SHA-256 does not match the verified lock")
        package = _package(args.archive, args.sha256)
        _identity(lock, package.manifest, package.original)
    else:
        package, lock = _remote(args.tag, root)
    if previous and previous["tag"] == args.tag:
        _require(lock == previous, "Release identity changed for the installed tag")
        return lock
    if previous:
        _require(previous["sourceCommit"] != lock["sourceCommit"] and previous["assetId"] != lock["assetId"],
                 "A new release requires a distinct commit and asset")
    if not args.dry_run:
        current = verify_installed(root) if any(_exists(path) for path in _targets(root)) else None
        _require(current == previous, "The installation changed during the update")
        _install(root, package, lock, previous is not None)
    return lock


def main(argv: list[str] | None = None, *, root: Path = Path(__file__).resolve().parents[1]) -> None:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("tag", nargs="?")
    mode.add_argument("--verify", action="store_true")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--lock", type=Path)
    parser.add_argument("--rollback", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    offline = [args.archive is not None, args.sha256 is not None, args.lock is not None]
    if any(offline) and not all(offline):
        parser.error("Supply --archive, --sha256 and --lock together")
    if args.verify and (any(offline) or args.rollback or args.dry_run):
        parser.error("Use --verify alone")
    try:
        with _exclusive():
            lock = _update(root, args)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(f"{lock['tag']} {lock['sourceCommit']} sha256:{lock['assetSha256']}")


if __name__ == "__main__":
    main()
