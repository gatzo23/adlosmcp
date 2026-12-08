"""GitHub Releases Update-Checker und optionales Self-Update für adlosmcp."""

from __future__ import annotations

import json
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

APP_VERSION = "1.0.0"
GITHUB_REPO = "gatzo23/adlosmcp"
RELEASES_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_WEB_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"
REPO_ROOT = Path(__file__).resolve().parent.parent


def _parse_version(tag: str) -> Tuple[int, ...]:
    cleaned = tag.strip().lstrip("vV").split("-", 1)[0]
    parts = []
    for part in cleaned.split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)
    return tuple(parts) or (0,)


def check_for_update(timeout: float = 4.0) -> dict:
    """Prüft die GitHub Releases API auf eine neuere Version von adlosmcp."""
    req = urllib.request.Request(
        RELEASES_API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"adlosmcp/{APP_VERSION}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        latest_tag = str(data.get("tag_name", "")).strip()
        html_url = str(data.get("html_url", RELEASES_WEB_URL)).strip() or RELEASES_WEB_URL
        if not latest_tag:
            return {"status": "unknown", "current": APP_VERSION, "latest": None, "url": RELEASES_WEB_URL}
        update_available = _parse_version(latest_tag) > _parse_version(APP_VERSION)
        return {
            "status": "update_available" if update_available else "up_to_date",
            "current": APP_VERSION,
            "latest": latest_tag,
            "url": html_url,
        }
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {"status": "no_release", "current": APP_VERSION, "latest": None, "url": RELEASES_WEB_URL}
        return {"status": "error", "current": APP_VERSION, "error": f"HTTP {exc.code}", "url": RELEASES_WEB_URL}
    except Exception as exc:
        return {"status": "error", "current": APP_VERSION, "error": str(exc), "url": RELEASES_WEB_URL}


def format_update_status_line() -> str:
    """Gibt eine kompakte einzeilige Update-Statusmeldung für /status zurück."""
    info = check_for_update()
    status = info.get("status")
    if status == "update_available":
        return f"⬆️ **adlosmcp Update verfügbar:** `{info['latest']}` (installiert: `v{APP_VERSION}`) – sende `/update now` oder siehe {info['url']}"
    if status == "up_to_date":
        return f"✅ **adlosmcp Version:** `v{APP_VERSION}` (aktuell)"
    return f"ℹ️ **adlosmcp Version:** `v{APP_VERSION}`"


def perform_git_update() -> str:
    """Aktualisiert eine per git clone installierte adlosmcp-Instanz per fast-forward pull."""
    if not (REPO_ROOT / ".git").exists():
        return (
            f"ℹ️ Diese Installation ist kein Git-Repository. "
            f"Lade die neueste Version manuell herunter: {RELEASES_WEB_URL}"
        )
    try:
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "pull", "--ff-only"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except Exception as exc:
        return f"❌ Git-Update fehlgeschlagen: {exc}"

    output = (res.stdout or res.stderr or "").strip()
    if res.returncode != 0:
        return f"❌ `git pull --ff-only` fehlgeschlagen:\n```\n{output}\n```"

    if "Already up to date" in output or "Bereits aktuell" in output:
        return f"✅ `adlosmcp` (`v{APP_VERSION}`) ist bereits auf dem neuesten Git-Stand."

    return (
        f"✅ **adlosmcp erfolgreich aktualisiert!**\n"
        f"```\n{output}\n```\n"
        "Starte den Dienst anschließend neu (z. B. `systemctl --user restart adlosmcp`), damit die neue Version aktiv wird."
    )
