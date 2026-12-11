"""Real runner fault cases: failures must be nonzero and release owned resources."""

import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest
from acceptance_support import ready_server

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("action", ["SIGINT", "SIGKILL", None])
def test_cli_control_fixture_distinguishes_shutdown_from_process_loss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, action: str | None
) -> None:
    report = tmp_path / "shutdown.json"
    monkeypatch.setenv("PYSX_SHUTDOWN_REPORT", str(report))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    command = [
        sys.executable,
        str(ROOT / "tests/cli_control_fixture.py"),
        "--app",
        "tests.transport_limits_fixture:host",
        "--port",
        str(port),
    ]
    with ready_server(command, input_pipe=True) as child:
        assert child.stdin is not None

        if action is None:
            child.stdin.close()
        else:
            child.stdin.write(action + "\n")
            child.stdin.flush()
        code = child.wait(timeout=10)

    if action == "SIGINT":
        assert code == 0
        assert json.loads(report.read_text()) == {
            "graphs": 0,
            "tasks": 0,
            "connections": 0,
            "created": 0,
            "cleaned": 0,
        }
    else:
        assert code != 0
        assert not report.exists()


def browser_run(environment: dict[str, str], *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", "tests/browser_runner.mjs", *arguments],
        cwd=ROOT,
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )


def test_browser_local_dependencies() -> None:
    for name in ("browser.mjs", "browser_todos.mjs"):
        source = (ROOT / "tests" / name).read_text()
        assert 'from "playwright"' in source
        assert "../../tests/node_modules" not in source


@pytest.mark.parametrize("arguments", [("--suite", "absent"), ("--suite", "other")])
def test_browser_empty_selection(arguments: tuple[str, ...]) -> None:
    result = browser_run({}, *arguments)
    assert result.returncode != 0
    assert "empty browser selection" in result.stderr
    assert "VERIFICATION PASSED" not in result.stdout


def test_browser_missing_engines(tmp_path: Path) -> None:
    result = browser_run({"PLAYWRIGHT_BROWSERS_PATH": str(tmp_path)})
    assert result.returncode != 0
    assert "Executable doesn't exist" in result.stderr
    assert "VERIFICATION PASSED" not in result.stdout


@pytest.mark.acceptance
def test_browser_occupied_port() -> None:
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen()
        port = occupied.getsockname()[1]
        result = browser_run({"PYSX_BROWSER_PORT": str(port)})
        assert result.returncode != 0
        assert "EADDRINUSE" in result.stderr
        assert "VERIFICATION PASSED" not in result.stdout
        # The runner never kills or takes over a listener it does not own.
        assert occupied.getsockname()[1] == port


@pytest.mark.acceptance
def test_browser_assertion_cleanup() -> None:
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    result = browser_run({"PYSX_BROWSER_PORT": str(port), "PYSX_BROWSER_FORCE_FAILURE": "1"})
    assert result.returncode != 0
    assert "forced assertion failure" in result.stderr
    assert "VERIFICATION PASSED" not in result.stdout
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", port))
        probe.listen()


def grammar_run(environment: dict[str, str], *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", "tests/grammar/runner.mjs", *arguments],
        cwd=ROOT,
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_grammar_token_assertions() -> None:
    result = grammar_run({}, "--suite", "injection")
    assert result.returncode == 0, result.stderr
    assert "3 fixtures, 16 assertions" in result.stdout
    assert "GRAMMAR VERIFICATION PASSED: injection" in result.stdout


def test_grammar_mutated_injection(tmp_path: Path) -> None:
    source = (ROOT / "editor/syntaxes/pysx.injection.tmLanguage.json").read_text()
    mutation = tmp_path / "mutation.json"
    mutation.write_text(source.replace("entity.name.type.class.pysx", "entity.name.type.broken"))
    result = grammar_run({"PYSX_INJECTION_GRAMMAR": str(mutation)})
    assert result.returncode != 0
    assert "scope assertion failed" in result.stderr
    assert "VERIFICATION PASSED" not in result.stdout


@pytest.mark.parametrize("failure", ["missing", "incompatible"])
def test_grammar_invalid_host(tmp_path: Path, failure: str) -> None:
    if failure == "incompatible":
        (tmp_path / "package.json").write_text(json.dumps({"publisher": "other", "name": "host"}))
    result = grammar_run({"PYSX_PYLANCE_EXTENSION": str(tmp_path)})
    assert result.returncode != 0
    assert "VERIFICATION PASSED" not in result.stdout
    assert ("ENOENT" if failure == "missing" else "incompatible host") in result.stderr


def test_grammar_empty_selection() -> None:
    result = grammar_run({}, "--suite", "absent")
    assert result.returncode != 0
    assert "empty grammar selection" in result.stderr


def editor_run(environment: dict[str, str], *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", "editor/test/runner.mjs", *arguments],
        cwd=ROOT,
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
        # Above the runner's own budget: three sequential 30s `uv run` steps
        # precede any deadline it enforces itself.
        timeout=180,
        check=False,
    )


def test_editor_discovery_and_fresh_build() -> None:
    result = editor_run({"PYSX_EDITOR_PROBE": "1"})
    assert result.returncode == 0, result.stderr
    decoded: object = json.loads(result.stdout)
    assert isinstance(decoded, dict)
    state = cast("dict[str, object]", decoded)
    assert state["root"] == str(ROOT) + os.sep
    assert isinstance(state["interpreter"], str)
    assert isinstance(state["workspace"], str)
    assert Path(state["interpreter"]).is_file()
    assert not Path(state["workspace"]).exists()
    assert "VERIFICATION PASSED" not in result.stdout


@pytest.mark.parametrize("candidate", ["executable", "directory"])
def test_editor_explicit_interpreter_skips_environment_discovery(candidate: str) -> None:
    script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const executable = process.argv[1], explicit = process.argv[2];
let discoveries = 0;
const vscode = {
  // The shared setup controller reads this at module load.
  ConfigurationTarget: { WorkspaceFolder: 3 },
  commands: { registerCommand: () => ({ dispose() {} }) },
  window: { showWarningMessage() {}, showInformationMessage() {} },
  workspace: {
    getWorkspaceFolder: () => null,
    workspaceFolders: [],
    getConfiguration: section => ({ get: () => section === "pysx" ? explicit : undefined }),
  },
  extensions: { getExtension: () => {
    discoveries++;
    assert.notEqual(explicit, executable, "explicit interpreter must not wait on Python startup");
    return { activate: async () => ({ environments: {
      getActiveEnvironmentPath: () => ({ path: executable }),
      resolveEnvironment: async () => ({ executable: { uri: { fsPath: executable } } }),
    } }) };
  } },
};
// authoring.js now loads shared modules through real `require`, so the stub has to be
// installed at the module level rather than only in the vm context.
const Module = require("node:module");
const realRequire = Module.prototype.require;
Module.prototype.require = function (name) {
  if (name === "vscode") return vscode;
  return realRequire.apply(this, arguments);
};
const select = vm.runInNewContext(fs.readFileSync("editor/authoring.js", "utf8") +
  "\ninterpreter;", {
    require: name => name === "vscode" ? vscode
      : require(name.startsWith(".") ? require("node:path").resolve("editor", name) : name),
    exports: {}, process,
  });
Module.prototype.require = realRequire;
select({ uri: {} }).then(result => {
  assert.equal(result, executable);
  assert.equal(discoveries, explicit === executable ? 0 : 1);
}).catch(error => { console.error(error); process.exitCode = 1; });
"""
    explicit = sys.executable if candidate == "executable" else str(Path(sys.executable).parent)
    result = subprocess.run(
        ["node", "-e", script, sys.executable, explicit],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("missing", ["PYSX_PYLANCE_EXTENSION", "PYSX_VSCODE_EXECUTABLE"])
def test_editor_missing_input(tmp_path: Path, missing: str) -> None:
    result = editor_run({missing: str(tmp_path / "absent")})
    assert result.returncode != 0
    assert "VERIFICATION PASSED" not in result.stdout
    assert ("ENOENT" if missing == "PYSX_PYLANCE_EXTENSION" else "missing VSCode") in result.stderr


@pytest.mark.parametrize("suite", ["diagnostics", "interpreter_routing"])
def test_editor_timeout_cleanup(tmp_path: Path, suite: str) -> None:
    state_file = tmp_path / "state.json"
    result = editor_run(
        {
            "PYSX_EDITOR_FORCE_TIMEOUT": "1",
            "PYSX_EDITOR_STATE_FILE": str(state_file),
        },
        "--suite",
        suite,
    )
    assert result.returncode != 0
    assert "editor deadline exceeded" in result.stderr
    decoded: object = json.loads(state_file.read_text())
    assert isinstance(decoded, dict)
    state = cast("dict[str, object]", decoded)
    assert isinstance(state["workspace"], str)
    workspace = Path(state["workspace"])
    assert workspace.is_dir()
    assert (workspace / "host-output.log").is_file()
    assert f"workspace retained: {workspace}" in result.stderr
    pid = str(state["pid"])
    command = (
        ["ps", "-o", "stat=", "-p", pid]
        if os.name == "posix"
        else ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV"]
    )
    process = subprocess.run(command, capture_output=True, text=True, timeout=5, check=False)

    if os.name == "posix":
        assert not process.stdout.strip() or process.stdout.strip().startswith("Z")
    else:
        assert pid not in process.stdout
    shutil.rmtree(workspace)


@pytest.mark.skipif(os.name != "posix", reason="executable fixture uses a POSIX shebang")
@pytest.mark.parametrize("host_exit", [0, 1])
def test_editor_host_failure_retains_early_output_and_profile_logs(
    tmp_path: Path, host_exit: int
) -> None:
    executable = tmp_path / "host"
    failure = (
        "Stopping the server timed out"
        if host_exit == 0
        else "timeout waiting for fixture readiness"
    )
    executable.write_text(
        f"#!{sys.executable}\n"
        "import pathlib, sys\n"
        "profile = pathlib.Path(sys.argv[sys.argv.index('--user-data-dir') + 1])\n"
        "logs = profile / 'logs' / 'fixture' / 'exthost'\n"
        "logs.mkdir(parents=True)\n"
        "(logs / 'exthost.log').write_text(\n"
        f"    '[error] Error: {failure}\\n'\n"
        "    '    at until (surface_suite.cjs:14:9)\\n')\n"
        "print('AssertionError: early host failure', flush=True)\n"
        "print('shutdown logging ' * 4000, flush=True)\n"
        "print('PYSX EDITOR CASES PASSED: 11', flush=True)\n"
        f"sys.exit({host_exit})\n"
    )
    executable.chmod(0o755)
    state_file = tmp_path / "state.json"
    result = editor_run(
        {
            "PYSX_VSCODE_EXECUTABLE": str(executable),
            "PYSX_EDITOR_STATE_FILE": str(state_file),
            "PYSX_DEPLOYMENT_LOGS": str(tmp_path / "artifacts"),
        },
        "--suite",
        "editor_surface",
    )
    assert result.returncode != 0
    assert (
        "editor host exited 1" if host_exit else "lifecycle failure in host logs"
    ) in result.stderr

    if host_exit:
        assert "AssertionError: early host failure" in result.stderr
    assert "EDITOR HOST LOG FINDINGS:" in result.stderr
    assert failure in result.stderr
    assert "at until (surface_suite.cjs:14:9)" in result.stderr
    assert "VERIFICATION PASSED" not in result.stdout
    state = json.loads(state_file.read_text())
    workspace = Path(state["workspace"])
    assert f"workspace retained: {workspace}" in result.stderr
    output = (workspace / "host-output.log").read_text()
    assert len(output) > 30000
    assert "AssertionError: early host failure" in output
    assert (workspace / "profile/logs/fixture/exthost/exthost.log").is_file()
    preserved = tmp_path / "artifacts" / workspace.name
    assert (preserved / "host-output.log").read_text() == output
    assert failure in (preserved / "logs/fixture/exthost/exthost.log").read_text()
    shutil.rmtree(workspace)


def test_editor_routing_wait_bounds_a_stalled_status_request() -> None:
    script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const until = vm.runInNewContext(fs.readFileSync("editor/test/routing_suite.cjs", "utf8") +
  "\nuntil;", {
    require: name => name === "vscode" ? {} : require(name), exports: {},
    setTimeout, clearTimeout,
  });
const watchdog = setTimeout(() => {
  console.error("the routing wait did not bound its stalled request");
  process.exit(1);
}, 1000);
(async () => {
  await assert.rejects(until(() => new Promise(() => {}), "stalled status request", 20),
    /timeout waiting for stalled status request/);
  assert.equal(await until(async () => "ready", "healthy status request", 20), "ready");
  await assert.rejects(until(async () => { throw new Error("server failed"); }, "failure", 20),
    /server failed/);
  console.log("BOUNDED ROUTING WAIT PASSED");
})().catch(error => { console.error(error); process.exitCode = 1; })
  .finally(() => clearTimeout(watchdog));
"""
    result = subprocess.run(
        ["node", "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=5, check=False
    )
    assert result.returncode == 0, result.stderr
    assert "BOUNDED ROUTING WAIT PASSED" in result.stdout


def test_editor_empty_selection() -> None:
    result = editor_run({}, "--suite", "absent")
    assert result.returncode != 0
    assert "empty editor selection" in result.stderr
