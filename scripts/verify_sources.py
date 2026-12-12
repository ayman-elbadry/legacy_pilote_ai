import json
import urllib.request
import pathlib
import hashlib
from datetime import datetime, timezone

root = pathlib.Path.cwd()
out = root / "datasets" / "license-evidence"
out.mkdir(parents=True, exist_ok=True)
choices = [
    (
        "bottlepy/bottle",
        "0.12.8",
        "813be605c1429ed8be53f159fa7c7b3c05dda79e",
        "LICENSE",
        "MIT",
        "Microframework autonome Python 2, faible volume et tests existants.",
    ),
    (
        "pallets/click",
        "3.3",
        "cdb37dc797ebc1057060586f293ccd50e410a1df",
        "LICENSE",
        "BSD-3-Clause",
        "Bibliothèque CLI Python 2 avec suite de tests historique.",
    ),
    (
        "psf/requests",
        "v2.2.1",
        "33735480f77891754304e7f13e3cdf83aaaa76aa",
        "LICENSE",
        "Apache-2.0",
        "Client HTTP Python 2 ; migration imports et dépendances, tests réseau à adapter.",
    ),
]
sources = []
for repo, tag, commit, license_file, license_id, reason in choices:
    url = "https://raw.githubusercontent.com/" + repo + "/" + commit + "/" + license_file
    request = urllib.request.Request(url, headers={"User-Agent": "LegacyPilot-AI"})
    raw = urllib.request.urlopen(request, timeout=30).read()
    text = raw.decode()
    target = out / (repo.replace("/", "-") + "-" + tag + ".txt")
    target.write_bytes(raw)
    request = urllib.request.Request(
        "https://api.github.com/repos/" + repo + "/git/trees/" + commit + "?recursive=1",
        headers={"User-Agent": "LegacyPilot-AI"},
    )
    tree = json.load(urllib.request.urlopen(request, timeout=30))
    tests = [
        item["path"]
        for item in tree["tree"]
        if "test" in item["path"].lower() and item["path"].endswith(".py")
    ]
    setup = [
        item["path"]
        for item in tree["tree"]
        if item["path"] in ["setup.py", "bottle.py", "click/core.py", "requests/__init__.py"]
    ]
    proof = {}
    for file in setup:
        req = urllib.request.Request(
            "https://raw.githubusercontent.com/" + repo + "/" + commit + "/" + file,
            headers={"User-Agent": "LegacyPilot-AI"},
        )
        code = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", errors="replace")
        proof[file] = [
            line
            for line in code.splitlines()
            if any(
                marker in line
                for marker in ["Python :: 2", "sys.version_info", "PY2", "iteritems", "unicode", "basestring"]
            )
        ][:12]
    sources.append(
        {
            "name": repo.split("/")[1],
            "url": "https://github.com/" + repo,
            "license": license_id,
            "tag": tag,
            "commit": commit,
            "retrieved_at": datetime.now(timezone.utc).date().isoformat(),
            "description": reason,
            "selection_reason": reason,
            "license_url": url,
            "license_evidence": str(target.relative_to(root)).replace("\\", "/"),
            "license_sha256": hashlib.sha256(raw).hexdigest(),
            "license_excerpt": text[:250],
            "test_files_count": len(tests),
            "test_files_sample": tests[:8],
            "legacy_evidence": proof,
            "execution_status": "not_executed_docker_unavailable",
        }
    )
    print(repo, license_id, len(tests), "test files; license downloaded")
(root / "datasets" / "sources.json").write_text(
    json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8"
)
