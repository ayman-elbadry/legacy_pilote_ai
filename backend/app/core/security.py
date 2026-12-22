import re
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit


class UnsafeInput(ValueError):
    pass


def sensitive_file(name: str) -> bool:
    parts = PurePosixPath(name).parts
    return any(
        (p.casefold().startswith(".env") and p.casefold() not in {".env.example", ".env.template"})
        or p.casefold() in {".npmrc", ".pypirc", ".netrc", "id_rsa", "id_ed25519"}
        or p.casefold().endswith((".pem", ".key", ".p12", ".pfx"))
        for p in parts
    )


def has_secret(data: bytes) -> bool:
    return bool(re.search(rb"gsk_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", data))


def public_payload(value):
    """Keep recorded actions/evidence, redact credential fields and known tokens."""
    if isinstance(value, dict):
        return {key: ("[REDACTED]" if str(key).casefold() in {"api_key", "groq_api_key", "authorization", "password", "access_token"}
                      else public_payload(item)) for key, item in value.items()
                if str(key).casefold() not in {"chain_of_thought", "reasoning_content", "private_reasoning"}}
    if isinstance(value, list):
        return [public_payload(item) for item in value]
    if isinstance(value, str):
        return re.sub(r"gsk_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._-]{16,}", "[REDACTED]", value)
    return value


def safe_path(root: Path, name: str) -> Path:
    if not name or "\\" in name or ":" in name or re.search(r'[\x00-\x1f<>"|?*]', name):
        raise UnsafeInput("Invalid path")
    if any(part in {"", ".", ".."} for part in name.rstrip("/").split("/")):
        raise UnsafeInput("Empty, dot or parent path component")
    parts = PurePosixPath(name)
    if parts.is_absolute() or any(p.casefold() in {"..", ".git"} for p in parts.parts):
        raise UnsafeInput("Path outside workspace or protected Git metadata")
    for part in parts.parts:
        stem = part.split(".")[0].upper()
        if part.endswith((" ", ".")) or stem in {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }:
            raise UnsafeInput("Non-portable or reserved filename")
    result = root.joinpath(*parts.parts).resolve()
    if not result.is_relative_to(root.resolve()):
        raise UnsafeInput("Path outside workspace")
    current = root
    for part in parts.parts:
        current = current / part
        if current.is_symlink() or current.is_junction():
            raise UnsafeInput("Symbolic links are forbidden")
        if current.is_file() and current.stat().st_nlink != 1:
            raise UnsafeInput("Hard links are forbidden")
    return result


def github_repository(url: str) -> tuple[str, str]:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.port
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise UnsafeInput("Only public https://github.com/owner/repository URLs are accepted")
    match = re.fullmatch(r"/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?", parsed.path)
    if not match or any(part.startswith(".") for part in match.groups()):
        raise UnsafeInput("Invalid GitHub repository URL")
    return match.group(1), match.group(2)
