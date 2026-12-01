# UnifiedSec — Open-Source Modular Python Cybersecurity Framework

[![License: AGPL v3](https://img.shields.io/badge/License-AGPLv3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![SAST: Bandit](https://img.shields.io/badge/SAST-Bandit-yellow.svg)](bandit.yaml)

**UnifiedSec** (`unifiedsec`) is a free, open-source, modular Python cybersecurity framework designed to eliminate fragmented security toolchains and expensive proprietary licensing overheads for developers, security engineers, researchers, and organizations.

Instead of stitching together incompatible scripts or paying for heavy commercial suites, **UnifiedSec** unifies **Network Reconnaissance**, **Applied Cryptography**, **ASGI/Django Web Defense Middleware**, **AI-Driven Anomaly Detection**, **Static Application Security Testing (SAST)**, **SOAR Playbook Orchestration**, **Exploit Research Contexts**, and **Security Knowledge Indexing** behind a single, zero-core-dependency Python package.

---

## Problem Solved & Societal Impact

Modern teams often face two barriers to strong application and infrastructure security:
1. **Tooling Fragmentation:** Security teams juggle separate tools for packet inspection, password hashing, HTTP security headers, SAST scanning, ML anomaly detection, and incident response automation.
2. **High Commercial Overheads:** Enterprise security platforms lock essential defensive capabilities behind costly per-seat or per-node subscriptions.

UnifiedSec provides a **single, extensible, community-owned foundation** with optional extras (`[network]`, `[crypto]`, `[pwn]`, `[ai]`, `[middleware]`, `[sast]`, `[all]`), enabling anyone—from students and indie builders to enterprise DevSecOps teams—to deploy production-grade security controls with minimal overhead.

---

## Theoretical Foundations & Design Principles

UnifiedSec is built on five core cybersecurity engineering principles:

1. **Zero-Trust Web & Header Hardening (Defense-in-Depth):**
   Enforces strict HTTP security headers (`SecurityHeaderPolicy`) and host-header validation (`normalize_allowed_hosts`, `is_host_allowed`) at the ASGI (`SecureDefaultASGIMiddleware`) and Django (`SecureDefaultDjangoMiddleware`) boundaries to mitigate Host Header Injection, clickjacking, MIME-sniffing, and cross-site attacks.
2. **Unsupervised Behavioral Anomaly Detection:**
   Uses `IsolationForest` (`ThreatDetector`) with automated mixed-type telemetry preprocessing (one-hot encoding for categorical protocol/port/source fields, coercion and sanitization of `inf`/`NaN` numeric telemetry) to score and flag anomalous network or application events without requiring pre-labeled attack datasets, served via a FastAPI microservice (`create_detection_service`).
3. **Shift-Left Static Application Security Testing (SAST):**
   Normalizes Bandit AST findings (`SASTFinding`, `SASTReport`, `scan_python_path`) into structured, machine-readable reports with configurable severity/confidence thresholds (`bandit.yaml`) for CI/CD gates.
4. **Safe-by-Default SOAR Automation (Human-in-the-Loop):**
   `PlaybookRunner` executes `PlaybookStep` workflows in **`dry_run=True` by default**, requires explicit approval callbacks for state-changing actions, and automatically redacts sensitive keys (`password`, `secret`, `token`, `key`) from audit logs (`_redact_mapping`).
5. **Modern Applied Cryptography & Lazy Modularity:**
   Provides authenticated symmetric encryption (`SymmetricEncryption` via Fernet: AES-128-CBC + HMAC-SHA256) and memory-hard password hashing (`hash_password` / `verify_password` via Argon2id/Argon2i in PyNaCl), while `LazyLoader` keeps the core package dependency-free until an extra is invoked.

---

## System Architecture

```text
┌──────────────────────────────────────────────────────────────────────────┐
│                         UnifiedSec (`unifiedsec`)                        │
│   Core Lazy Loader (`core.lazy.LazyLoader`)  |  SOAR (`PlaybookRunner`)  │
└───────────────────┬──────────────────────────────────┬───────────────────┘
                    │                                  │
        ┌───────────┴───────────┐          ┌───────────┴───────────┐
        │   Offensive & Recon   │          │  Defensive & DevSecOps│
        ├───────────────────────┤          ├───────────────────────┤
        │ • network/scanner.py  │          │ • middleware/         │
        │   tcp_syn_scan()      │          │   ASGI & Django WAF   │
        │   arp_scan()          │          │ • crypto/             │
        │ • pwn/context.py      │          │   Fernet + Argon2id   │
        │   set_context()       │          │ • sast/bandit.py      │
        └───────────────────────┘          │   scan_python_path()  │
                                           │ • ai/                 │
                                           │   ThreatDetector + API│
                                           │ • knowledge/          │
                                           │   KnowledgeCatalog    │
                                           └───────────────────────┘
```

---

## Feature Map & Implementation Status

| Module | Implemented Components | Status | Optional Extra |
| :--- | :--- | :--- | :--- |
| **`unifiedsec.core`** | `LazyLoader` for on-demand module loading | Implemented | Core (no deps) |
| **`unifiedsec.crypto`** | `SymmetricEncryption` (Fernet), `hash_password`, `verify_password` (Argon2id/Argon2i) | Implemented & Tested | `[crypto]` |
| **`unifiedsec.middleware`** | `SecurityHeaderPolicy`, `normalize_allowed_hosts`, `is_host_allowed`, `SecureDefaultASGIMiddleware`, `SecureDefaultDjangoMiddleware` | Implemented & Tested | `[middleware]` |
| **`unifiedsec.ai`** | `ThreatDetector` (IsolationForest `.fit`, `.fit_predict`, `.predict`, `.score`, `.detect`), `create_detection_service` (FastAPI `/detect`, `/health`) | Implemented | `[ai]` |
| **`unifiedsec.sast`** | `SASTFinding`, `SASTReport`, `scan_python_path` (Bandit JSON normalizer) | Implemented & Tested | `[sast]` |
| **`unifiedsec.soar`** | `PlaybookStep`, `ExecutionResult`, `PlaybookRunner` (dry-run default, approval gates, secret redaction) | Implemented & Tested | Core (no deps) |
| **`unifiedsec.knowledge`** | `KnowledgeAsset`, `KnowledgeCatalog`, `load_default_catalog`, `find_default_knowledge_root` + SQLite vector DB scripts (`knowledge/vector_db/`) | Implemented & Tested | Core (no deps) |
| **`unifiedsec.network`** | `tcp_syn_scan`, `arp_scan` (Scapy wrappers) | Implemented (requires root/raw sockets) | `[network]` |
| **`unifiedsec.pwn`** | `set_context`, `get_context_manager` (Pwntools wrappers) | Implemented | `[pwn]` |

---

## Installation & Quickstart

```bash
# 1. Clone the repository
git clone https://github.com/surajsurve4511/UnifiedSec.git
cd UnifiedSec

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate

# 3. Install core (zero dependencies) or specific extras
pip install -e .
pip install -e ".[crypto,middleware,sast]"
pip install -e ".[all]"

# 4. Run the test suite
pytest tests/ -v

# 5. Run SAST self-audit
bandit -c bandit.yaml -r unifiedsec/
```

---

## Pending Work & Roadmap (Call for Contributors)

We welcome open-source contributors! Key areas currently open for development:
- [ ] **Unified CLI (`unifiedsec`):** Expose `scan`, `sast`, `detect`, `soar`, and `catalog` subcommands via `[project.scripts]` in `pyproject.toml`.
- [ ] **Network Module Expansion:** Add `python-nmap` service/OS fingerprinting and `impacket` protocol auditing helpers alongside `tcp_syn_scan` and `arp_scan`.
- [ ] **SOAR Connectors:** Add built-in playbook action adapters for webhooks, Slack/Discord alerts, and SIEM log ingestion.
- [ ] **Expanded Test Coverage:** Add mocked unit tests for `unifiedsec.network`, `unifiedsec.pwn`, and FastAPI `create_detection_service`.
- [ ] **MITRE ATT&CK Enrichment:** Map `ThreatDetector` and `SASTReport` findings directly to MITRE ATT&CK technique IDs in `KnowledgeCatalog`.

See [CONTRIBUTING.md](CONTRIBUTING.md) to get started.

---

## Legal, Licensing & Attribution

- **Open-Source License:** Licensed under the **GNU Affero General Public License v3.0 or later (`AGPL-3.0-or-later`)** — see [LICENSE](LICENSE).
  - You are free to use, study, modify, and share this software.
  - **Copyleft & Network Use:** Any distributed derivative work or network-hosted service (SaaS/API) built from UnifiedSec must also be released under AGPL-3.0 with full attribution to **Suraj Prakash Surve**.
  - **Patent Protection:** AGPL-3.0 includes an explicit patent grant and patent-retaliation clause.
- **Research & Prior Art Citation:** See [CITATION.cff](CITATION.cff) (or click **"Cite this repository"** on GitHub).
- **Commercial / Proprietary Licensing:** If your organization wishes to integrate UnifiedSec into a closed-source commercial product or proprietary SaaS without AGPL-3.0 obligations, or seeks enterprise consulting/support, please contact **Suraj Prakash Surve** (`@surajsurve4511` / [surajsurve4511.github.io](https://surajsurve4511.github.io)).
