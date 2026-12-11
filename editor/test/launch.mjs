import { runTests } from "@vscode/test-electron";
import { fileURLToPath } from "node:url";
import path from "node:path";

const input = JSON.parse(process.env.PYSX_EDITOR_INPUT);
// A launcher invoked from VSCode must not become another Node extension host.
for (const name of Object.keys(process.env)) {
  if (name.startsWith("VSCODE_") || name === "ELECTRON_RUN_AS_NODE" || name === "NODE_OPTIONS" || name === "DYLD_LIBRARY_PATH") delete process.env[name];
}
if (process.env.PYSX_EDITOR_FORCE_TIMEOUT === "1") {
  await new Promise((resolve) => setTimeout(resolve, 60000));
}
await runTests({
  version: "1.140.0",
  vscodeExecutablePath: input.executable,
  extensionDevelopmentPath: [input.extension, input.host.directory, input.pythonExtension, ...(input.ruffExtension ? [input.ruffExtension] : [])],
  extensionTestsPath: fileURLToPath(new URL("suite.cjs", import.meta.url)),
  extensionTestsEnv: { PYSX_EDITOR_WORKSPACE: input.workspace,
    PYSX_EDITOR_TRACE: ["editor_surface", "template_import_usage"].includes(input.suite)
      ? "1" : process.env.PYSX_EDITOR_TRACE ?? "",
    PYSX_EDITOR_SUITE: input.suite, PYSX_EDITOR_PYTHON: input.python ?? "",
    PYSX_EDITOR_PERFORMANCE: process.env.PYSX_EDITOR_PERFORMANCE ?? "",
    PYSX_EDITOR_ACTIVATION_ORDER: process.env.PYSX_EDITOR_ACTIVATION_ORDER ?? "client-first",
    PYSX_EDITOR_CHECKOUT: input.checkout,
    PYSX_EDITOR_PACKAGED_MANIFEST: process.env.PYSX_EDITOR_PACKAGED_MANIFEST ?? "",
    PYSX_EDITOR_TRACE_FILE: process.env.PYSX_EDITOR_TRACE_FILE ?? "",
    PYSX_EDITOR_ALTERNATE_PYTHON: input.alternate ?? "",
    PYSX_EDITOR_BARE_PYTHON: input.bare ?? "",
    PYSX_EDITOR_APPLICATION: input.application ?? "",
    PYSX_EDITOR_REPOSITORY: input.repository ?? "",
    PYSX_EDITOR_ROUTING_MODE: input.routingMode ?? "resident" },
  launchArgs: [input.root, "--user-data-dir", path.join(input.workspace, "profile"),
    "--extensions-dir", path.join(input.workspace, "extensions"),
    "--skip-welcome", "--skip-release-notes", "--disable-workspace-trust", "--no-sandbox"],
});
