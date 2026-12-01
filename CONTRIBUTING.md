# Contributing to UnifiedSec

Thank you for your interest in contributing to **UnifiedSec**! Our mission is to provide a free, open-source, unified cybersecurity framework so developers, researchers, and organizations can secure their systems without expensive proprietary software overheads.

## How to Contribute

1. **Fork the repository** and create a feature branch (`git checkout -b feat/your-feature`).
2. **Set up a local environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -e ".[all]"
   ```
3. **Run tests and SAST checks** before committing:
   ```bash
   pytest tests/ -v
   bandit -c bandit.yaml -r unifiedsec/
   ```
4. **Keep modules dependency-light**: Use lazy optional imports (see `unifiedsec/core/lazy.py` and module `_import_*` helpers) so `pip install unifiedsec` remains zero-dependency at the core.
5. **Submit a Pull Request** describing the problem solved, tests added, and documentation updates.

## Priority Areas for Contributors
- Expanding `unifiedsec/network/` with Nmap and Impacket wrappers.
- Adding CLI entrypoints (`unifiedsec scan`, `unifiedsec detect`, `unifiedsec catalog`).
- Extending `unifiedsec/soar/` with webhook, Slack, and SIEM connectors.
- Adding more unit & integration tests across optional extras (`network`, `pwn`, `ai`).

## Licensing & Commercial Inquiries
UnifiedSec is licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0-or-later)**.
- Any derivative work or network-hosted service (SaaS) based on UnifiedSec must remain open-source under AGPL-3.0 with full attribution to **Suraj Prakash Surve**.
- For **commercial/proprietary licensing** (without AGPL-3.0 copyleft obligations), enterprise support, or research partnerships, please contact **Suraj Prakash Surve** via GitHub (`@surajsurve4511`) or [surajsurve4511.github.io](https://surajsurve4511.github.io).
