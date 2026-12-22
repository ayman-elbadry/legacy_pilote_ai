import io
import re
import shutil
import stat
import ssl
import zipfile
from pathlib import Path
from uuid import uuid4

import httpx

from app.core.security import UnsafeInput, github_repository, safe_path, sensitive_file, has_secret


def extract_zip(data: bytes, destination: Path, settings) -> dict:
    if len(data) > settings.max_archive_bytes:
        raise UnsafeInput("Archive exceeds upload limit")
    destination.mkdir(parents=True, exist_ok=False)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > settings.max_files:
                raise UnsafeInput("Too many archive entries")
            if sum(item.file_size for item in members) > settings.max_expanded_bytes:
                raise UnsafeInput("Archive exceeds expanded size limit")
            seen = set()
            written = 0
            for item in members:
                if sensitive_file(item.filename):
                    raise UnsafeInput(
                        "Remove credentials and private configuration before importing a project"
                    )
                target = safe_path(destination, item.filename)
                mode = item.external_attr >> 16
                if stat.S_ISLNK(mode) or (mode and stat.S_IFMT(mode) not in {0, stat.S_IFREG, stat.S_IFDIR}):
                    raise UnsafeInput("Links and special files are forbidden")
                if item.flag_bits & 1 or item.compress_size and item.file_size / item.compress_size > 300:
                    raise UnsafeInput("Encrypted archive or suspicious compression ratio")
                normalized = str(target).casefold()
                if normalized in seen:
                    raise UnsafeInput("Duplicate archive path")
                seen.add(normalized)
                if item.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, target.open("xb") as output:
                    while chunk := source.read(65536):
                        written += len(chunk)
                        if written > settings.max_expanded_bytes:
                            raise UnsafeInput("Expanded size limit exceeded")
                        output.write(chunk)
                if has_secret(target.read_bytes()):
                    raise UnsafeInput("Credential-like content detected; remove secrets before importing")
        files = [item for item in destination.rglob("*") if item.is_file()]
        if not files:
            raise UnsafeInput("Empty project")
        directories = list(destination.iterdir())
        root = directories[0] if len(directories) == 1 and directories[0].is_dir() else destination
        return {"path": str(root.resolve()), "files": len(files), "bytes": written}
    except Exception:
        # destination is a fresh UUID child, never a caller supplied source directory.
        shutil.rmtree(destination)
        raise


def import_github(url: str, ref: str, destination: Path, settings):
    owner, repository = github_repository(url)
    if ref and not re.fullmatch(r"[A-Za-z0-9_./-]{1,120}", ref):
        raise UnsafeInput("Invalid repository revision")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "LegacyPilot-AI"}
    with httpx.Client(
        timeout=30, follow_redirects=False, headers=headers, verify=ssl.create_default_context()
    ) as client:
        response = client.get(f"https://api.github.com/repos/{owner}/{repository}/commits/{ref or 'HEAD'}")
        response.raise_for_status()
        commit = response.json()["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise UnsafeInput("Invalid resolved commit")
        data = bytearray()
        with client.stream(
            "GET", f"https://codeload.github.com/{owner}/{repository}/zip/{commit}"
        ) as archive:
            archive.raise_for_status()
            for chunk in archive.iter_bytes():
                data.extend(chunk)
                if len(data) > settings.max_archive_bytes:
                    raise UnsafeInput("Repository exceeds download limit")
    result = extract_zip(bytes(data), destination, settings)
    return {**result, "commit": commit, "name": repository, "archive_data": bytes(data)}


def isolated_workspace(source: Path, root: Path) -> Path:
    destination = root / str(uuid4())
    destination.mkdir(parents=True)
    for item in source.rglob("*"):
        relative = item.relative_to(source)
        if ".git" in relative.parts:
            continue
        if item.is_symlink() or item.is_junction():
            raise UnsafeInput("Symbolic links forbidden")
        target = safe_path(destination, relative.as_posix())
        if item.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(item, target)
    return destination.resolve()
