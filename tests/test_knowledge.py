from pathlib import Path

from unifiedsec.knowledge import KnowledgeCatalog


def test_catalog_indexes_and_searches_local_knowledge(tmp_path: Path):
    root = tmp_path / "knowledge"
    bug = root / "BugHunting"
    cert = root / "CISSP"
    practice = root / "practice" / "python keylogger"
    bug.mkdir(parents=True)
    cert.mkdir(parents=True)
    practice.mkdir(parents=True)

    (bug / "README.md").write_text("# Bug Bounty\n\nOWASP web testing and reports.", encoding="utf-8")
    (cert / "CISSP_Study_Guide.pdf").write_text("", encoding="utf-8")
    (practice / "README.md").write_text("# Keylogger practice", encoding="utf-8")

    catalog = KnowledgeCatalog(root)

    assert len(catalog.assets) == 3
    web_results = catalog.search("owasp web")
    assert web_results[0].title == "BugHunting"
    assert "web" in web_results[0].domains

    assert catalog.search("keylogger") == []
    sensitive_results = catalog.search("keylogger", include_sensitive=True)
    assert sensitive_results[0].safety == "sensitive"


def test_catalog_builds_goal_learning_path(tmp_path: Path):
    root = tmp_path / "knowledge"
    (root / "CyberSecurity" / "CompTIA Network+").mkdir(parents=True)
    (root / "Forensics").mkdir(parents=True)
    (root / "CyberSecurity" / "CompTIA Network+" / "readme.md").write_text(
        "# Network+ fundamentals\n\nNetwork security and troubleshooting.",
        encoding="utf-8",
    )
    (root / "Forensics" / "readme.md").write_text(
        "# Incident forensics\n\nBlue team analysis.",
        encoding="utf-8",
    )

    catalog = KnowledgeCatalog(root)
    path = catalog.learning_path("blue-team")

    assert [asset.safety for asset in path] == ["defensive", "defensive"]
    assert {asset.title for asset in path} == {"CompTIA Network+", "Forensics"}
