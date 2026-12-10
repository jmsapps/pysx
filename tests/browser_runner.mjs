import { spawn, spawnSync } from "node:child_process";
import { createServer } from "node:net";
import { fileURLToPath } from "node:url";
import playwright from "playwright";

const root = fileURLToPath(new URL("../", import.meta.url));
// Browser bundles carry their own native libraries; GUI/toolchain overrides can
// otherwise make Firefox load an incompatible Homebrew NSS library on macOS.
if (process.platform === "darwin") delete process.env.DYLD_LIBRARY_PATH;
const args = process.argv.slice(2);
let suite = null;
for (let i = 0; i < args.length; i += 2) {
  if (args[i] !== "--suite" || !args[i + 1]) {
    throw new Error("expected --suite NAME");
  }
  suite = args[i + 1];
}
const registry = [
  { suite: "validate_integrated", cases: [
    [0, "integrated_tutorial_fixture", "browser_integrated.mjs", "INTEGRATED TUTORIAL BROWSER PASSED"],
  ] },
  { suite: "tutorial_website", cases: [
    [0, "tutorial_fixture", "browser_tutorial.mjs", "TUTORIAL WEBSITE BROWSER PASSED"],
  ] },
  { suite: "corpus_executable", cases: [
    [5, "todos", "browser_todo_edit.mjs", "TODO EDIT BROWSER PASSED"],
    [4, "hello", "browser_hello.mjs", "HELLO BROWSER PASSED"],
    [0, "attributes", "browser_attributes.mjs", "ATTRIBUTES BROWSER PASSED"],
    [1, "effects", "browser_effects.mjs", "EFFECTS BROWSER PASSED"],
    [3, "operators", "browser_operator_catalog.mjs", "OPERATOR CATALOG BROWSER PASSED"],
  ] },
  { suite: "editor_browser", cases: [
    [0, "qualification_fixture", "browser_qualification.mjs", "QUALIFICATION BROWSER PASSED"],
  ] },
  { suite: "browser_recovery_example", cases: [
    [0, "browser_recovery", "browser_checkpoint_example.mjs", "BROWSER RECOVERY EXAMPLE PASSED"],
  ] },
  { suite: "browser_recovery", cases: [
    [0, "browser_checkpoint_fixture", "browser_checkpoint.mjs", "BROWSER RECOVERY PASSED"],
    [1, null, "browser_checkpoint_restart.mjs", "CHECKPOINT RESTART BROWSER PASSED"],
  ] },
  { suite: "development", cases: [
    [0, "development_fixture", "browser_development.mjs", "DEVELOPMENT EXAMPLE BROWSER PASSED"],
    [1, "development_no_inspector_fixture", "browser_development.mjs", "DEVELOPMENT EXAMPLE BROWSER PASSED"],
  ] },
  { suite: "inspector_tracing", cases: [
    [0, "inspector_fixture", "browser_inspector.mjs", "INSPECTOR TRACING BROWSER PASSED"],
  ] },
  { suite: "state_preserving", cases: [
    [0, "hot_fixture", "browser_hot.mjs", "STATE PRESERVING BROWSER PASSED"],
  ] },
  { suite: "volatile_preserving", cases: [
    [0, "volatile_hot_fixture", "browser_hot.mjs", "VOLATILE PRESERVING BROWSER PASSED"],
  ] },
  { suite: "installed_serve", cases: [
    [0, "dev_fixture", "browser_dev.mjs", "INSTALLED SERVE BROWSER PASSED"],
  ] },
  { suite: "watch_restart", cases: [
    [0, null, "browser_watch_restart.mjs", "WATCH RESTART BROWSER PASSED"],
  ] },
  { suite: "diagnostics_example", cases: [
    [0, "diagnostics", "browser_diagnostics_example.mjs", "DIAGNOSTICS EXAMPLE BROWSER PASSED"],
  ] },
  { suite: "diagnostics_actions", cases: [
    [0, "diagnostics_fixture", "browser_diagnostics.mjs", "DIAGNOSTICS ACTIONS BROWSER PASSED"],
  ] },
  { suite: "durable_state", cases: [
    [0, "durable_state_fixture", "browser_durable_state.mjs", "DURABLE STATE EXAMPLE BROWSER PASSED"],
  ] },
  { suite: "operational_topology", cases: [
    [0, "deployment_fixture", "browser_deployment.mjs", "OPERATIONAL TOPOLOGY BROWSER PASSED"],
  ] },
  { suite: "owner_routing", cases: [
    [0, "ownership_fixture", "browser_ownership.mjs", "OWNER ROUTING BROWSER PASSED"],
  ] },
  { suite: "session_security", cases: [
    [0, "session_security", "browser_session_security.mjs", "SESSION SECURITY EXAMPLE BROWSER PASSED"],
  ] },
  { suite: "deployment_security", cases: [
    [0, "tls_proxy", "browser_security_proxy.mjs", "DEPLOYMENT SECURITY BROWSER PASSED"],
  ] },
  { suite: "rendering_bootstrap", cases: [
    [0, "security_rendering", "browser_security_rendering.mjs", "RENDERING BOOTSTRAP BROWSER PASSED"],
  ] },
  { suite: "principal_origin", cases: [
    [0, "security_standalone", "browser_security.mjs", "PRINCIPAL ORIGIN BROWSER PASSED"],
    [1, "security_asgi", "browser_security.mjs", "PRINCIPAL ORIGIN BROWSER PASSED"],
  ] },
  { suite: "bounded_reconnect", cases: [
    [0, "reconnect_fixture", "browser_reconnect.mjs", "BOUNDED RECONNECT BROWSER PASSED"],
    [1, "expired_reconnect_fixture", "browser_reconnect.mjs", "BOUNDED RECONNECT BROWSER PASSED"],
    [2, "legacy_expired_reconnect_fixture", "browser_reconnect.mjs", "BOUNDED RECONNECT BROWSER PASSED"],
  ] },
  { suite: "current_state", cases: [
    [0, "resume_fixture", "browser_resume.mjs", "CURRENT STATE BROWSER PASSED"],
  ] },
  { suite: "shape_protocol", cases: [
    [0, "counter", "browser_transport.mjs", "SHAPE PROTOCOL BROWSER PASSED"],
  ] },
  { suite: "resources", cases: [
    [0, "resources", "browser_resources.mjs", "RESOURCES EXAMPLE BROWSER PASSED"],
  ] },
  { suite: "host_config", cases: [
    [0, "host_standalone", "browser_hosts.mjs", "HOST CONFIG BROWSER PASSED"],
    [1, "host_asgi", "browser_hosts.mjs", "HOST CONFIG BROWSER PASSED"],
  ] },
  { suite: "serialized_async", cases: [
    [0, "async_fixture", "browser_async.mjs", "SERIALIZED ASYNC BROWSER PASSED"],
  ] },
  { suite: "meaningful_http", cases: [
    [0, "http_fixture", "browser_http.mjs", "MEANINGFUL HTTP BROWSER PASSED"],
  ] },
  { suite: "fallback_empty", cases: [
    [0, "recovery", "browser_fallback.mjs", "FALLBACK EXAMPLE BROWSER PASSED"],
    [1, "todos", "browser_empty.mjs", "EMPTY FILTER BROWSER PASSED"],
  ] },
  { suite: "recovery", cases: [
    [0, "recovery", "browser_fallback.mjs", "FALLBACK EXAMPLE BROWSER PASSED"],
  ] },
  { suite: "local_failure", cases: [
    [0, "recovery_fixture", "browser_recovery.mjs", "LOCAL FAILURE BROWSER PASSED"],
  ] },
  { suite: "boundary_error", cases: [
    [0, "counter", "browser_errors.mjs", "BOUNDARY ERROR BROWSER PASSED"],
  ] },
  { suite: "keyed_rows", cases: [
    [0, "keyed_rows", "browser_keyed_rows.mjs", "KEYED ROWS EXAMPLE BROWSER PASSED"],
  ] },
  { suite: "identity_cleanup", cases: [
    [0, "keyed_fixture", "browser_keyed.mjs", "KEYED BROWSER PASSED"],
    [1, "composition", "browser_tree.mjs", "TREE BROWSER PASSED"],
    [2, "keyed_snapshot_fixture", "browser_keyed_snapshot.mjs", "KEYED SNAPSHOT BROWSER PASSED"],
  ] },
  { suite: "granular_keyed", cases: [
    [0, "keyed_fixture", "browser_keyed.mjs", "KEYED BROWSER PASSED"],
  ] },
  { suite: "stable_paths", cases: [
    [0, "identity_fixture", "browser_identity.mjs", "IDENTITY BROWSER PASSED"],
  ] },
  { suite: "navigation_example", cases: [
    [0, "navigation", "browser_navigation_example.mjs", "NAVIGATION EXAMPLE BROWSER PASSED"],
  ] },
  { suite: "fragment_scrolling", cases: [
    [0, "fragments_fixture", "browser_fragments.mjs", "FRAGMENT BROWSER PASSED"],
  ] },
  { suite: "navigation_native", cases: [
    [0, "routing_fixture", "browser_navigation.mjs", "NAVIGATION BROWSER PASSED"],
  ] },
  { suite: "templates_example", cases: [
    [0, "templates", "browser_templates.mjs", "TEMPLATES BROWSER PASSED"],
  ] },
  { suite: "render_snapshot", cases: [
    [0, "control_fixture", "browser_control.mjs", "CONTROL BROWSER PASSED"],
    [0, "snapshot_fixture", "browser_snapshot.mjs", "SNAPSHOT BROWSER PASSED"],
  ] },
  { suite: "branches_loops", cases: [
    [0, "control_fixture", "browser_control.mjs", "CONTROL BROWSER PASSED"],
  ] },
  { suite: "styled_authoring", cases: [
    [0, "authoring_fixture", "browser_authoring.mjs", "AUTHORING BROWSER PASSED"],
    [0, "composition", "browser_tree.mjs", "TREE BROWSER PASSED"],
    [0, "themes", "browser_themes.mjs", "THEMES BROWSER PASSED"],
  ] },
  { suite: "components_example", cases: [
    [0, "composition", "browser_tree.mjs", "TREE BROWSER PASSED"],
  ] },
  { suite: "composition_recursive", cases: [
    [0, "tree_fixture", "browser_tree.mjs", "TREE BROWSER PASSED"],
  ] },
  { suite: "stable_component", cases: [
    [0, "components_fixture", "browser_components.mjs", "COMPONENTS BROWSER PASSED"],
  ] },
  { suite: "themes_example", cases: [
    [0, "themes", "browser_themes.mjs", "THEMES BROWSER PASSED"],
  ] },
  { suite: "styling_diagnostics", cases: [
    [0, "styled_fixture", "browser_styled.mjs", "STYLED BROWSER PASSED"],
    [1, "styles_fixture", "browser_styles.mjs", "STYLES BROWSER PASSED"],
  ] },
  { suite: "reactive_css", cases: [
    [0, "styles_fixture", "browser_styles.mjs", "STYLES BROWSER PASSED"],
  ] },
  { suite: "styled_bases", cases: [
    [0, "styled_fixture", "browser_styled.mjs", "STYLED BROWSER PASSED"],
  ] },
  { suite: "events_example", cases: [
    [0, "events", "browser_keyboard.mjs", "KEYBOARD BROWSER PASSED"],
  ] },
  { suite: "accessible_keyboard", cases: [
    [0, "keyboard_fixture", "browser_keyboard.mjs", "KEYBOARD BROWSER PASSED"],
  ] },
  { suite: "owned_dom", cases: [
    [0, "dom_fixture", "browser_dom.mjs", "DOM BROWSER PASSED"],
  ] },
  { suite: "events_immediate", cases: [
    [0, "events_fixture", "browser_events.mjs", "EVENTS BROWSER PASSED"],
  ] },
  { suite: "forms_example", cases: [
    [0, "forms", "browser_forms.mjs", "FORMS BROWSER PASSED"],
  ] },
  { suite: "bindings_form", cases: [
    [0, "forms_fixture", "browser_forms.mjs", "FORMS BROWSER PASSED"],
  ] },
  { suite: "serialization_live", cases: [
    [0, "native_fixture", "browser_serialization.mjs", "SERIALIZATION BROWSER PASSED"],
  ] },
  { suite: "example_reconnect", cases: [
    [0, "reconnect", "browser_example_reconnect.mjs", "EXAMPLE RECONNECT BROWSER PASSED"],
    [0, "reconnect_timeout_fixture", "browser_example_reconnect.mjs", "EXAMPLE RECONNECT BROWSER PASSED"],
  ] },
  { suite: "examples", cases: [
    [0, "counter", "browser.mjs", "BROWSER ACCEPTANCE PASSED"],
    [1, "todos", "browser_todos.mjs", "TODOS BROWSER ACCEPTANCE PASSED"],
  ] },
  { suite: "cascade", cases: [
    [0, null, "browser_architecture.mjs", "ARCHITECTURE CASCADE PASSED"],
  ] },
  { suite: "adoption", cases: [
    [0, "adoption", "browser_adoption.mjs", "ARCHITECTURE ADOPTION PASSED"],
  ] },
  { suite: "editor_surface", cases: [
    [0, "diagnostics_fixture", "browser_diagnostics.mjs", "DIAGNOSTICS ACTIONS BROWSER PASSED"],
    [1, "authoring_fixture", "browser_authoring.mjs", "AUTHORING BROWSER PASSED"],
  ] },
  { suite: "nginx_proxy", cases: [
    [0, "nginx_proxy_fixture", "browser_nginx_proxy.mjs", "NGINX PROXY BROWSER PASSED"],
  ] },
  { suite: "browser_behaviors", cases: [
    [0, "behaviors_fixture", "browser_behaviors.mjs", "BROWSER BEHAVIORS PASSED"],
  ] },
  { suite: "browser_storage", cases: [
    [0, "storage_fixture", "browser_storage.mjs", "BROWSER STORAGE PASSED"],
  ] },
  { suite: "template_ergonomics", cases: [
    [0, "reactive_state", "browser_operators.mjs", "OPERATORS BROWSER PASSED"],
  ] },
];
const CONTAINER_SUITES = new Set(["deployment_fixture", "durable_state_fixture"]);
const RESUME_TRACED = new Set([
  "reconnect",
  "reconnect_timeout_fixture",
  "durable_state_fixture",
  "deployment_fixture",
]);
// Keyed on what the host can actually run rather than on its name: a Windows
// container host and a runner with no Docker at all fail these suites for the
// same reason, and a developer machine with Linux containers runs them.
const linuxContainers = (() => {
  const found = spawnSync("docker", ["info", "--format", "{{.OSType}}"], { encoding: "utf8" });
  return found.status === 0 && found.stdout.trim() === "linux";
})();
const selections = registry.filter((entry) => !suite || entry.suite === suite);
if (!selections.length) throw new Error("empty browser selection");

const children = new Set();
async function stop(child) {
  if (child.exitCode !== null || child.signalCode !== null) return;
  const exited = new Promise((resolve) => child.once("exit", resolve));
  const kill = (signal) => {
    if (process.platform === "win32") {
      spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"]);
    } else {
      try { process.kill(-child.pid, signal); } catch (error) {
        if (!["ESRCH", "EPERM"].includes(error.code)) throw error;
      }
    }
  };
  kill("SIGTERM");
  const timer = setTimeout(() => kill("SIGKILL"), child.cleanupTimeout ?? 3000);
  await exited;
  clearTimeout(timer);
}
async function cleanup() { await Promise.all([...children].map(stop)); }
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => { void cleanup().finally(() => process.exit(1)); });
}
function start(command, argv, environment = {}) {
  const child = spawn(command, argv, {
    cwd: root, detached: process.platform !== "win32",
    env: { ...process.env, ...environment }, stdio: ["ignore", "pipe", "pipe"],
  });
  children.add(child);
  return child;
}
async function wait(child, ready = null, timeout = 30000) {
  let output = "";
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(new Error(`child timeout: ${output}`)), timeout);
    function finish(error) {
      clearTimeout(timer);
      child.off("error", failed); child.off("close", closed);
      child.stdout.off("data", read); child.stderr.off("data", read);
      // Nothing reads these pipes once the child is ready, so a chatty server
      // would block writing into a full buffer and everything it reports after
      // startup would be lost with it. Keep draining into a bounded tail.
      if (!child.draining) {
        child.draining = true;
        const drain = (data) => { child.tail = (`${child.tail ?? ""}${data}`).slice(-200000); };
        child.stdout.on("data", drain); child.stderr.on("data", drain);
      }
      if (error) reject(error); else resolve();
    }
    const failed = (error) => finish(error);
    // "close" rather than "exit": the child's final stdout line is still
    // buffered when "exit" fires, and finish() detaches the data handlers.
    const closed = (code) => finish(code === 0 && !ready ? null : new Error(`child exited ${code}: ${output}`));
    const read = (data) => {
      output = (output + data.toString()).slice(-20000);
      if (ready && output.includes(ready)) finish();
    };
    child.on("error", failed); child.on("close", closed);
    child.stdout.on("data", read); child.stderr.on("data", read);
  });
  return output;
}
async function freePort(requested = 0) {
  const server = createServer();
  await new Promise((resolve, reject) => {
    server.once("error", reject); server.listen(requested, "127.0.0.1", resolve);
  });
  const port = server.address().port;
  await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  return port;
}
try {
  const python = start("uv", ["run", "--project", ".", "python", "-c", "import sys; print(sys.executable)"]);
  const interpreter = (await wait(python)).trim();
  if (!interpreter) throw new Error("missing selected interpreter");
  for (const engine of ["chromium", "firefox", "webkit"]) {
    // Preflight ensures an absent engine cannot silently reduce coverage.
    const browser = await playwright[engine].launch(); await browser.close();
  }
  let total = 0;
  let caseTotal = 0;
  const skipped = [];
  for (const selection of selections) {
  const cases = selection.cases;
  let selectedAssertions = 0;
  for (const [index, name, script, banner] of cases) {
    // These suites assert a Linux production deployment through real Linux
    // containers, so a host without them reports the case as skipped rather
    // than counting it as covered.
    if (CONTAINER_SUITES.has(name) && !linuxContainers) {
      console.log(`SKIPPED: ${name} needs a Linux container runtime, which this host has not got`);
      skipped.push(name);
      continue;
    }
    const port = name ? await freePort(process.env.PYSX_BROWSER_PORT ? Number(process.env.PYSX_BROWSER_PORT) + index : 0) : 0;
    const server = name ? start(interpreter, name === "reconnect_timeout_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_reconnect_timeout_fixture:app", "--port", String(port)] :
      name === "integrated_tutorial_fixture" ?
      ["tests/browser_tutorial_fixture.py", "--port", String(port), "--packaged"] :
      name === "tutorial_fixture" ?
      ["tests/browser_tutorial_fixture.py", "--port", String(port)] :
      name === "nginx_proxy_fixture" ?
      ["tests/browser_nginx_proxy_fixture.py", "--port", String(port)] :
      name === "development_fixture" ?
      ["tests/browser_development_fixture.py", "--port", String(port)] :
      name === "development_no_inspector_fixture" ?
      ["tests/browser_development_fixture.py", "--port", String(port), "--no-inspect"] :
      name === "inspector_fixture" ?
      ["tests/browser_inspector_fixture.py", "--port", String(port)] :
      name === "hot_fixture" ?
      ["tests/browser_hot_fixture.py", "--port", String(port)] :
      name === "volatile_hot_fixture" ?
      ["tests/browser_hot_fixture.py", "--port", String(port), "--volatile"] :
      name === "dev_fixture" ?
      ["tests/browser_dev_fixture.py", "--port", String(port)] :
      name === "durable_state_fixture" ?
      ["tests/browser_deployment_fixture.py", "--port", String(port), "--example"] :
      name === "diagnostics_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_diagnostics_fixture:app", "--port", String(port)] :
      name === "deployment_fixture" ?
      ["tests/browser_deployment_fixture.py", "--port", String(port)] :
      name === "ownership_fixture" ?
      ["tests/browser_ownership_fixture.py", "--port", String(port)] :
      name === "tls_proxy" ?
      ["tests/browser_security_proxy_fixture.py", "--port", String(port)] :
      name === "security_rendering" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_security_rendering_fixture:host", "--port", String(port)] :
      name?.startsWith("security_") ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_security_fixture:host", "--port", String(port), ...(name === "security_asgi" ? ["--asgi"] : [])] :
      name?.startsWith("host_") ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_host_fixture:host", "--port", String(port), ...(name === "host_asgi" ? ["--asgi"] : [])] :
      name === "behaviors_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_behaviors_fixture:app", "--port", String(port)] :
      name === "storage_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_storage_fixture:app", "--port", String(port)] :
      name === "keyed_snapshot_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_keyed_snapshot_fixture:app", "--port", String(port)] :
      name === "resume_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_resume_fixture:app", "--port", String(port)] :
      name === "browser_checkpoint_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_checkpoint_fixture:app", "--port", String(port)] :
      ["reconnect_fixture", "expired_reconnect_fixture", "legacy_expired_reconnect_fixture"].includes(name) ?
      ["-m", "pysx.hosting.server", "--app", `tests.browser_reconnect_fixture:${name === "reconnect_fixture" ? "host" : name === "legacy_expired_reconnect_fixture" ? "legacy_expired_host" : "expired_host"}`, "--port", String(port)] :
      name === "http_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_http_fixture:app", "--port", String(port)] :
      name === "async_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_async_fixture:app", "--port", String(port)] :
      name === "resources" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_resources_fixture:app", "--port", String(port)] :
      name === "qualification_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_qualification_fixture:app", "--port", String(port)] :
      name === "keyed_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_keyed_fixture:app", "--port", String(port)] :
      name === "identity_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_identity_fixture:app", "--port", String(port)] :
      name === "keyboard_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_keyboard_fixture:app", "--port", String(port)] :
      name === "recovery_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_recovery_fixture:app", "--port", String(port)] :
      name === "routing_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_routing_fixture:app", "--port", String(port)] :
      name === "fragments_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_fragments_fixture:app", "--port", String(port)] :
      name === "components_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_components_fixture:app", "--port", String(port)] :
      name === "tree_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_tree_fixture:app", "--port", String(port)] :
      name === "snapshot_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_snapshot_fixture:app", "--port", String(port)] :
      name === "control_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_control_fixture:app", "--port", String(port)] :
      name === "authoring_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_authoring_fixture:app", "--port", String(port)] :
      name === "styled_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_styled_fixture:app", "--port", String(port)] :
      name === "styles_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_styles_fixture:app", "--port", String(port)] :
      name === "dom_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_dom_fixture:app", "--port", String(port)] :
      name === "events_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_events_fixture:app", "--port", String(port)] :
      name === "forms_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_forms_fixture:app", "--port", String(port)] :
      name === "native_fixture" ?
      ["-m", "pysx.hosting.server", "--app", "tests.browser_fixture:app", "--port", String(port)] :
      name === "adoption" ?
      ["-m", "tests.prototypes.standalone_host", "--port", String(port)] :
      ["run_example.py", "run", name, "--port", String(port)],
      RESUME_TRACED.has(name) ? {PYSX_TRACE_RESUME: "1"} : {}) : null;
    if (server) {
      const deployment = name === "deployment_fixture" || name === "durable_state_fixture";
      if (deployment) server.cleanupTimeout = 45000;
      if (["tutorial_fixture", "integrated_tutorial_fixture"].includes(name)) server.cleanupTimeout = 20000;
      await wait(server, name === "host_asgi" || name === "security_asgi" ? "Uvicorn running" : "pysx ready",
        deployment ? 180000 : ["tutorial_fixture", "integrated_tutorial_fixture"].includes(name) ? 60000 : 15000);
    }
    for (const engine of ["chromium", "firefox", "webkit"]) {
      const suite = start(process.execPath, [`tests/${script}`, String(port)], { PYSX_BROWSER_ENGINE: engine, PYSX_BROWSER_CASE: name ?? "" });
      // A browser timeout usually means the server refused the request, so its
      // own output belongs in the failure rather than in a discarded buffer.
      const output = await wait(suite, null,
        ["browser_tutorial.mjs", "browser_watch_restart.mjs"].includes(script) ? 180000 : 60000).catch((error) => {
        throw server?.tail ? new Error(`${error.message}\n--- server ---\n${server.tail}`) : error;
      });
      if (!output.includes(banner)) throw new Error(`missing suite banner: ${output}`);
      if (process.env.PYSX_BROWSER_FORCE_FAILURE === "1") throw new Error("forced assertion failure");
      const count = output.split("\n").filter((line) => line.startsWith("  ok  ")).length;
      if (!count) throw new Error("empty assertions");
      for (const line of output.split("\n")) {
        if (line.startsWith("QUALIFICATION BROWSER SAMPLES: ") ||
            line.startsWith("TLS COOKIE POLICY: ")) console.log(line);
      }
      total += count;
      selectedAssertions += count;
      console.log(`${engine}: ${name ?? "cascade"}, 1 case, ${count} assertions`);
    }
    if (server) await stop(server);
  }
  await cleanup();
  caseTotal += cases.length * 3;
  const covered = cases.filter(([, name]) => !skipped.includes(name)).length;
  console.log(`BROWSER VERIFICATION PASSED: ${selection.suite} (${covered * 3} cases, ${selectedAssertions} assertions`
    + `${skipped.length ? `, skipped ${skipped.join(", ")}` : ""})`);
  }
  if (selections.length > 1) console.log(`BROWSER VERIFICATION PASSED: all selected (${caseTotal} cases, ${total} assertions)`);
} catch (error) {
  console.error(error);
  for (const child of children) for (const line of (child.tail ?? "").split("\n")) {
    if (line.includes("Resume waiting trace:") || line.includes("Resume refusal trace:"))
      console.error(line);
  }
  await cleanup();
  process.exitCode = 1;
}
