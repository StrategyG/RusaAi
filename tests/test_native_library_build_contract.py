"""Regression checks for the four image native-library security contracts."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NATIVE_SCRIPT = ROOT / "docker" / "build-patched-native-libs.sh"


def test_pinned_expat_download_is_official_and_verified_before_extract():
    script = NATIVE_SCRIPT.read_text(encoding="utf-8")
    assert 'expat_archive="expat-2.11.0.tar.xz"' in script
    assert "https://github.com/libexpat/libexpat/releases/download/R_2_11_0/" in script
    assert "downloads.sourceforge.net" not in script
    assert "--proto =https --proto-redir =https" in script
    digest = "61e7614b602201c28a189dafee78f5bceaee192bbde46a930752ff09cf5542fa"
    assert script.index(digest) < script.index("tar -xJf")
    assert script.index("sha256sum --check --status") < script.index("tar -xJf")
    assert 'pyexpat.EXPAT_VERSION != expat_version' in script
    assert 'expat_version != "expat_2.11.0"' in script


@pytest.mark.parametrize("dockerfile", [
    "Dockerfile",
    "Dockerfile.worker",
    "Dockerfile.agent-sandbox",
    "Dockerfile.rag-mcp",
])
def test_all_images_verify_expat_binding_and_sqlite_at_runtime(dockerfile):
    content = (ROOT / dockerfile).read_text(encoding="utf-8")
    assert "RUN sh /tmp/build-patched-native-libs.sh" in content
    assert 'expat_version != "expat_2.11.0" or pyexpat.EXPAT_VERSION != expat_version' in content
    assert 'linked_library(pyexpat, "/usr/local/lib/libexpat.so.1")' in content
    assert 'linked_library(_sqlite3, "/usr/local/lib/libsqlite3.so")' in content
    assert "sqlite3.sqlite_version_info < (3, 54, 1)" in content
    assert "expat_2.10.0" not in content


def test_worker_uses_fixed_cli_from_signed_repo_and_enforces_minimum():
    content = (ROOT / "Dockerfile.worker").read_text(encoding="utf-8")
    assert "signed-by=/etc/apt/keyrings/docker.asc" in content
    assert "ARG DOCKER_CE_CLI_VERSION=5:29.10.2-1~debian.13~trixie" in content
    assert 'docker-ce-cli=${DOCKER_CE_CLI_VERSION}' in content
    assert "dpkg --compare-versions" in content
    assert "ge '5:29.10.2-1~debian.13~trixie'" in content
    assert "Worker image must ship Docker CLI only" in content
