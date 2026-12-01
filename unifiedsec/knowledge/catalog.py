"""
Local cybersecurity knowledge catalog.

The catalog indexes repository-owned learning resources without importing
heavy PDF parsing dependencies. Markdown/text files contribute headings;
PDF and document files are indexed from their folder and file names.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Iterable, Sequence


TEXT_SUFFIXES = {".md", ".txt"}
DOCUMENT_SUFFIXES = {".pdf", ".docx"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | DOCUMENT_SUFFIXES

MAX_TEXT_BYTES = 128_000

DOMAIN_KEYWORDS = {
    "network": ("network", "netflow", "packet", "tcp", "udp", "dns", "port", "traffic"),
    "web": ("web", "owasp", "xss", "sql", "ssrf", "csrf", "http", "burp", "zap"),
    "crypto": ("crypto", "cryptography", "cipher", "encryption", "hash", "caesar"),
    "forensics": ("forensics", "incident", "memory", "disk", "analysis"),
    "governance": ("cissp", "casp", "security+", "policy", "risk", "compliance"),
    "bug-bounty": ("bug bounty", "bughunting", "hackerone", "bugcrowd", "intigriti"),
    "linux": ("linux", "kali", "bash", "shell"),
    "python": ("python", "scripting", "automation"),
    "reverse-engineering": ("reverse", "binary", "shellcode", "assembly", "rop"),
    "social-engineering": ("social engineering", "phishing", "osint"),
    "threat-detection": ("ai", "anomaly", "detection", "soc", "siem", "blue team"),
    "practice": ("practice", "lab", "project", "ctf", "hackathon"),
}

LEVEL_KEYWORDS = {
    "beginner": ("beginner", "basic", "fundamental", "network+", "security+", "roadmap"),
    "intermediate": ("intermediate", "bug bounty", "oscp", "pentest", "web application"),
    "advanced": ("advanced", "casp", "cissp", "reverse", "exploit", "shellcode", "awae"),
}

SENSITIVE_KEYWORDS = (
    "keylogger",
    "metasploit",
    "hacking android",
    "shellcoder",
    "shellcode",
    "exploit",
    "malware",
)

DUAL_USE_KEYWORDS = (
    "bug bounty",
    "bughunting",
    "ethical hacking",
    "oscp",
    "pentest",
    "penetration",
    "red team",
    "kali",
)

DEFENSIVE_KEYWORDS = (
    "cissp",
    "casp",
    "security+",
    "network+",
    "forensics",
    "blue team",
    "incident",
    "risk",
    "governance",
)

GOAL_DOMAINS = {
    "blue-team": ("network", "threat-detection", "forensics", "governance", "linux", "python"),
    "soc": ("network", "threat-detection", "forensics", "linux", "python"),
    "bug-bounty": ("web", "bug-bounty", "network", "python", "practice"),
    "certification": ("governance", "network", "linux"),
    "python-security": ("python", "crypto", "network", "threat-detection"),
}


@dataclass(frozen=True)
class KnowledgeAsset:
    """A single indexed learning or reference asset."""

    path: str
    title: str
    kind: str
    domains: tuple[str, ...]
    level: str
    safety: str
    headings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class KnowledgeCatalog:
    """Index and search a local cybersecurity knowledge folder."""

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        self.assets: list[KnowledgeAsset] = []
        self.refresh()

    @classmethod
    def discover(cls, start: str | Path | None = None) -> "KnowledgeCatalog":
        root = find_default_knowledge_root(start)
        if root is None:
            raise FileNotFoundError("Could not find a knowledge folder from the current project")
        return cls(root)

    def refresh(self) -> list[KnowledgeAsset]:
        if not self.root.exists():
            raise FileNotFoundError(f"Knowledge folder does not exist: {self.root}")

        assets: list[KnowledgeAsset] = []
        for path in sorted(self.root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
                continue
            assets.append(self._build_asset(path))

        self.assets = assets
        return assets

    def search(
        self,
        query: str = "",
        *,
        domains: Sequence[str] | None = None,
        level: str | None = None,
        safety: str | None = None,
        include_sensitive: bool = False,
        limit: int = 10,
    ) -> list[KnowledgeAsset]:
        """Return ranked assets for a query and optional filters."""

        domain_filter = {domain.lower() for domain in domains or ()}
        query_tokens = _tokenize(query)
        ranked: list[tuple[int, KnowledgeAsset]] = []

        for asset in self.assets:
            if not include_sensitive and asset.safety == "sensitive":
                continue
            if safety and asset.safety != safety:
                continue
            if level and asset.level != level:
                continue
            if domain_filter and not domain_filter.intersection(asset.domains):
                continue

            haystack = " ".join((asset.title, " ".join(asset.domains), " ".join(asset.headings))).lower()
            score = 1 if not query_tokens else 0
            for token in query_tokens:
                if token in haystack:
                    score += 4
                if token in asset.title.lower():
                    score += 3
                if token in asset.domains:
                    score += 2

            if score:
                ranked.append((score, asset))

        ranked.sort(key=lambda item: (-item[0], item[1].safety, item[1].title))
        return [asset for _, asset in ranked[:limit]]

    def by_domain(self, domain: str, *, include_sensitive: bool = False) -> list[KnowledgeAsset]:
        return self.search(domains=[domain], include_sensitive=include_sensitive, limit=len(self.assets))

    def learning_path(self, goal: str = "blue-team", *, max_items: int = 8) -> list[KnowledgeAsset]:
        """Build a small path from the indexed resources for a common goal."""

        normalized_goal = goal.lower().strip().replace(" ", "-")
        domains = GOAL_DOMAINS.get(normalized_goal, tuple(_tokenize(goal)))
        candidates = self.search(
            domains=domains,
            include_sensitive=False,
            limit=len(self.assets),
        )
        level_rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
        safety_rank = {"defensive": 0, "dual-use": 1, "sensitive": 2}

        candidates.sort(
            key=lambda asset: (
                level_rank.get(asset.level, 3),
                safety_rank.get(asset.safety, 3),
                asset.title,
            )
        )
        return candidates[:max_items]

    def manifest(self) -> list[dict[str, object]]:
        return [asset.to_dict() for asset in self.assets]

    def _build_asset(self, path: Path) -> KnowledgeAsset:
        rel_path = path.relative_to(self.root)
        text = _read_text_sample(path) if path.suffix.lower() in TEXT_SUFFIXES else ""
        headings = _extract_headings(text)
        searchable = " ".join((str(rel_path), text[:10_000])).lower()

        return KnowledgeAsset(
            path=str(rel_path),
            title=_title_from_path(path),
            kind=_kind_from_suffix(path.suffix),
            domains=_classify_domains(searchable),
            level=_classify_level(searchable),
            safety=_classify_safety(searchable),
            headings=headings,
        )


def load_default_catalog(root: str | Path | None = None) -> KnowledgeCatalog:
    """Load a catalog from an explicit root or the nearest project knowledge folder."""

    if root is not None:
        return KnowledgeCatalog(root)
    return KnowledgeCatalog.discover()


def find_default_knowledge_root(start: str | Path | None = None) -> Path | None:
    bases = []
    if start is not None:
        bases.append(Path(start).expanduser().resolve())
    bases.append(Path.cwd().resolve())
    bases.extend(Path(__file__).resolve().parents)

    seen: set[Path] = set()
    for base in bases:
        for candidate_base in (base, *base.parents):
            if candidate_base in seen:
                continue
            seen.add(candidate_base)
            candidate = candidate_base / "knowledge"
            if candidate.is_dir():
                return candidate
    return None


def _read_text_sample(path: Path) -> str:
    data = path.read_bytes()[:MAX_TEXT_BYTES]
    return data.decode("utf-8-sig", errors="ignore")


def _extract_headings(text: str) -> tuple[str, ...]:
    headings: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*$", line)
        if match:
            headings.append(_normalize_space(match.group(1)))
    return tuple(headings[:24])


def _title_from_path(path: Path) -> str:
    name = path.stem if path.stem.lower() not in {"readme", "readme.md"} else path.parent.name
    title = re.sub(r"[_\-]+", " ", name)
    title = re.sub(r"\s+", " ", title).strip()
    return title or path.name


def _kind_from_suffix(suffix: str) -> str:
    suffix = suffix.lower()
    if suffix == ".md":
        return "markdown"
    if suffix == ".txt":
        return "text"
    if suffix == ".pdf":
        return "pdf"
    if suffix == ".docx":
        return "document"
    return "file"


def _classify_domains(text: str) -> tuple[str, ...]:
    domains = [
        domain
        for domain, keywords in DOMAIN_KEYWORDS.items()
        if any(keyword in text for keyword in keywords)
    ]
    return tuple(domains or ["general"])


def _classify_level(text: str) -> str:
    for level, keywords in LEVEL_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            return level
    return "reference"


def _classify_safety(text: str) -> str:
    if any(keyword in text for keyword in SENSITIVE_KEYWORDS):
        return "sensitive"
    if any(keyword in text for keyword in DUAL_USE_KEYWORDS):
        return "dual-use"
    if any(keyword in text for keyword in DEFENSIVE_KEYWORDS):
        return "defensive"
    return "defensive"


def _tokenize(value: str | Iterable[str]) -> list[str]:
    if isinstance(value, str):
        raw = value
    else:
        raw = " ".join(value)
    return [token for token in re.split(r"[^a-z0-9+.-]+", raw.lower()) if token]


def _normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
