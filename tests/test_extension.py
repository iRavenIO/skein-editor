"""The program of the VS Code extension."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tests.test_vscode import VSCODE, read


def test_the_package_says_what_it_runs_and_what_it_needs() -> None:
    package = read("package.json")
    assert package["main"] == "./dist/extension.js"
    assert package["activationEvents"] == ["onLanguage:skein"]
    assert package["capabilities"]["untrustedWorkspaces"]["supported"] == "limited"
    command = package["contributes"]["configuration"]["properties"]["skein.command"]
    assert command["scope"] == "machine" and command["default"] == ["uv", "run", "skein"]
    assert command["type"] == "array" and command["items"] == {"type": "string"}


def test_the_versions_are_pinned_and_locked() -> None:
    package = read("package.json")
    lock: dict[str, Any] = json.loads((VSCODE / "package-lock.json").read_text(encoding="utf-8"))
    asked = {**package["dependencies"], **package["devDependencies"]}
    assert set(asked) == {"vscode-languageclient", "esbuild"}
    for name, version in asked.items():
        assert version[0].isdigit(), name
        assert lock["packages"][f"node_modules/{name}"]["version"] == version


def test_each_bundled_package_has_its_licence_in_a_file_that_ships() -> None:
    lock = json.loads((VSCODE / "package-lock.json").read_text(encoding="utf-8"))
    said = (VSCODE / "THIRD_PARTY_LICENSES.txt").read_text(encoding="utf-8")
    bundled = [
        (where.rpartition("node_modules/")[2], found["version"])
        for where, found in lock["packages"].items()
        if where and not found.get("dev")
    ]
    assert bundled
    for name, version in bundled:
        assert f"{name} {version}" in said, name
    ignored = (VSCODE / ".vscodeignore").read_text(encoding="utf-8")
    assert "node_modules/**" in ignored and "THIRD_PARTY" not in ignored


def test_the_packages_and_the_bundle_stay_out_of_git() -> None:
    paths = ["vscode/node_modules/x", "vscode/dist/extension.js"]
    done = subprocess.run(
        ["git", "check-ignore", *paths], cwd=VSCODE.parent, capture_output=True, text=True
    )
    assert done.stdout.split() == paths


def test_no_shell_runs_the_command() -> None:
    code = (VSCODE / "extension.js").read_text(encoding="utf-8")
    assert "shell: false" in code and "shell: true" not in code
    assert "workspaceValue" not in code


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")


@needs_node
def test_node_reads_the_program_and_the_bundle() -> None:
    files = ["extension.js", "build.js"]
    if (VSCODE / "dist" / "extension.js").is_file():
        files.append("dist/extension.js")
    for name in files:
        done = subprocess.run(["node", "--check", str(VSCODE / name)], capture_output=True)
        assert done.returncode == 0, done.stderr.decode()


def run(scenario: str, folder: Path) -> list[dict[str, Any]]:
    """The extension in Node with a false editor; what it did, in order."""
    for name in ("one", "two"):
        (folder / name / "flows").mkdir(parents=True, exist_ok=True)
        (folder / name / "skein.toml").write_text("")
    script = str(VSCODE.parent / "tests" / "fake_extension.js")
    done = subprocess.run(
        ["node", script, scenario, str(folder)], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stderr
    found: list[dict[str, Any]] = json.loads(done.stdout)
    return found


def starts(log: list[dict[str, Any]]) -> list[list[str]]:
    return [entry["start"] for entry in log if "start" in entry]


DEFAULT = ["uv", "run", "skein", "lsp"]


@needs_node
def test_no_trust_no_start_and_trust_given_later_starts_once(tmp_path: Path) -> None:
    assert run("no-trust", tmp_path) == []
    log = run("trust-later", tmp_path)
    assert log[0] == {"granted": True} and starts(log) == [DEFAULT]


@needs_node
@pytest.mark.parametrize("scenario", ["workspace-setting", "folder-setting"])
def test_a_command_of_the_workspace_is_ignored(scenario: str, tmp_path: Path) -> None:
    assert starts(run(scenario, tmp_path)) == [DEFAULT]


@needs_node
def test_the_command_of_the_person_is_used(tmp_path: Path) -> None:
    assert starts(run("own-setting", tmp_path)) == [["mine", "lsp"]]


@needs_node
def test_a_failed_start_says_what_to_do_and_can_be_tried_again(tmp_path: Path) -> None:
    log = run("fails-then-works", tmp_path)
    assert starts(log) == [DEFAULT, DEFAULT]
    (told,) = [entry for entry in log if "message" in entry]
    assert told["buttons"] == ["Try again"]
    assert "uv run skein add editor" in told["message"]
    assert "`pip install skein-editor`" in told["message"]
    assert "git+" not in told["message"]
    assert starts(run("lock-changes", tmp_path)) == [DEFAULT, DEFAULT]


@needs_node
def test_each_project_has_its_own_server(tmp_path: Path) -> None:
    log = run("two-projects", tmp_path)
    assert sorted(e["cwd"] for e in log if "start" in e) == [
        str(tmp_path / "one"),
        str(tmp_path / "two"),
    ]


@needs_node
def test_a_setting_changed_during_the_start_restarts_once(tmp_path: Path) -> None:
    log = run("slow", tmp_path)
    steps = [next(iter(entry)) for entry in log]
    assert steps == ["start", "released", "stop", "start"]


@needs_node
def test_a_flow_opened_during_a_restart_gets_one_server(tmp_path: Path) -> None:
    log = run("opened-slow", tmp_path)
    assert [Path(e["cwd"]).name for e in log if "start" in e] == ["one", "two", "one"]


def of(log: list[dict[str, Any]], what: str) -> list[str]:
    return [Path(entry[what]).name for entry in log if what in entry]


@needs_node
@pytest.mark.parametrize("scenario", ["removed", "removed-slow"])
def test_a_removed_folder_stops_its_own_server_and_clears_its_problems(
    scenario: str, tmp_path: Path
) -> None:
    log = run(scenario, tmp_path)
    assert len(starts(log)) == 2
    assert of(log, "stop") == ["two"] and of(log, "cleared") == ["two"]
    assert not [entry for entry in log if "message" in entry]
    if scenario == "removed-slow":  # the stop waits for the start
        steps = [next(iter(entry)) for entry in log]
        assert steps.index("released") < steps.index("stop")


@needs_node
def test_an_added_folder_with_an_open_flow_starts_one_server(tmp_path: Path) -> None:
    log = run("added", tmp_path)
    assert [Path(e["cwd"]).name for e in log if "start" in e] == ["one", "two"]
    assert of(log, "stop") == []


@needs_node
def test_an_added_folder_starts_nothing_without_trust(tmp_path: Path) -> None:
    assert starts(run("added-no-trust", tmp_path)) == []
