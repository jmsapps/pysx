const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vscode = require("vscode");

async function until(predicate, label, timeout = 15000) {
  const started = Date.now();
  const deadline = started + timeout;
  let polls = 0;
  while (Date.now() < deadline) {
    polls += 1;
    if (predicate()) return;
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error(`timeout waiting for ${label} after ${((Date.now() - started) / 1000).toFixed(3)}s (budget ${timeout}ms), ${polls} polls`);
}
exports.run = async function () {
  if (process.env.PYSX_EDITOR_SUITE === "validate_integrated") return require("./integrated_suite.cjs").run();
  if (process.env.PYSX_EDITOR_SUITE === "save_latency") return require("./save_suite.cjs").run();
  if (process.env.PYSX_EDITOR_SUITE === "authoring") return require("./authoring_suite.cjs").run();
  if (process.env.PYSX_EDITOR_SUITE === "client_verify") return require("./client_suite.cjs").run();
  if (process.env.PYSX_EDITOR_SUITE === "interpreter_routing") return require("./routing_suite.cjs").run();
  if (process.env.PYSX_EDITOR_SUITE === "navigation_latency") {
    const mode = process.env.PYSX_EDITOR_ROUTING_MODE ?? "resident";
    const extension = vscode.extensions.getExtension("jmsapps.pysx");
    await vscode.workspace.getConfiguration("pysx")
      .update("useLanguageServer", mode !== "worker", vscode.ConfigurationTarget.Workspace);
    await vscode.workspace.getConfiguration("pysx")
      .update("pythonPath", process.env.PYSX_EDITOR_PYTHON, vscode.ConfigurationTarget.Workspace);
    await extension.activate();
    const started = Date.now();
    const progress = (label) => console.log(
      `PYSX NAVIGATION: ${label} (${((Date.now() - started) / 1000).toFixed(1)}s)`);
    const labels = await require("./navigation_latency_suite.cjs").run(mode, progress);
    console.log(`PYSX EDITOR CASES PASSED: ${labels.length} (${labels.join(", ")})`);
    return;
  }
  if (["editor_surface", "template_import_usage"].includes(process.env.PYSX_EDITOR_SUITE)) {
    return require("./surface_suite.cjs").run();
  }
  const extension = vscode.extensions.getExtension("jmsapps.pysx");
  assert(extension, "fresh extension registered");
  await extension.activate();
  assert(extension.isActive, "actual extension activation");
  const pylance = vscode.extensions.getExtension("ms-python.vscode-pylance");
  assert(pylance, "actual Pylance registered");
  console.log(`VSCode ${vscode.version}; Pylance ${pylance.packageJSON.version}`);

  if (process.env.PYSX_EDITOR_SUITE === "packaging") {
    // Compare against this checkout's real root; a hardcoded path fragment would
    // pass vacuously on any other machine or CI runner.
    const checkout = (process.env.PYSX_EDITOR_CHECKOUT ?? "").replace(/[\\/]+$/, "");
    assert(checkout && path.isAbsolute(checkout), "checkout root supplied to the host");
    assert(!fs.existsSync(path.join(extension.extensionPath, "pysx-root.json")), "portable artifact excludes checkout metadata");
    const source = fs.readFileSync(path.join(extension.extensionPath, "extension.js"), "utf8");
    assert(!source.includes(checkout) && !source.includes("pysx-root.json"), "no baked checkout path");
    await vscode.workspace.getConfiguration("pysxProof").update("python", process.env.PYSX_EDITOR_PYTHON, vscode.ConfigurationTarget.Workspace);
    const result = await vscode.commands.executeCommand("pysxProof.launch");
    assert(result, "actual child stdio response");
    assert.equal(result.serverInfo.name, "pysx-architecture-proof");
    assert.equal(result.proof.transport, "stdio");
    assert.equal(result.proof.isolated, true);
    assert.equal(result.proof.shutdown, true);
    assert(result.proof.executable.startsWith(path.dirname(process.env.PYSX_EDITOR_PYTHON)), "selected installed interpreter used");
    assert(!result.proof.sys_path.some(
      (item) => item === checkout || item.startsWith(checkout + path.sep)),
      "no checkout import path");
    // Colour defaults travel in the packaged manifest. A literal foreground here
    // would outrank the active theme and the user's own token customisation.
    const packagedManifest = process.env.PYSX_EDITOR_PACKAGED_MANIFEST;
    assert(packagedManifest && fs.existsSync(packagedManifest), "shipped manifest extracted from its VSIX");
    const contributes = JSON.parse(fs.readFileSync(packagedManifest, "utf8")).contributes;
    assert(!("editor.tokenColorCustomizations" in contributes.configurationDefaults),
      "packaged configuration defaults ship no TextMate token colours");
    assert(!JSON.stringify(contributes.configurationDefaults).includes("foreground"),
      "no packaged configuration default carries a literal foreground");
    for (const colour of contributes.colors) {
      for (const [variant, value] of Object.entries(colour.defaults)) {
        assert(/^[a-zA-Z]/.test(value), `${colour.id} ${variant} is a theme reference, not ${value}`);
      }
    }
    assert.notEqual(
      contributes.colors.find((item) => item.id === "pysx.markup.class").defaults.dark,
      contributes.colors.find((item) => item.id === "pysx.markup.type").defaults.dark,
      "packaged native and custom component colours stay distinguishable");
    const grammar = JSON.parse(fs.readFileSync(path.join(path.dirname(packagedManifest),
      contributes.grammars[0].path), "utf8"));
    for (const scope of ["entity.name.type.class.pysx", "keyword.other.pysx",
      "variable.other.readwrite.pysx"]) {
      assert(JSON.stringify(grammar).includes(`"${scope}"`), `packaged grammar uses ${scope}`);
    }
    console.log("PYSX EDITOR CASES PASSED: 4 (portable activation, installed isolated stdio initialize, clean shutdown, theme-resolved colour contributions)");
    return;
  }

  await vscode.workspace.getConfiguration("pysx").update("pythonPath", process.env.PYSX_EDITOR_PYTHON, vscode.ConfigurationTarget.Workspace);
  const filename = path.join(vscode.workspace.workspaceFolders[0].uri.fsPath, "diagnostics.py");
  fs.writeFileSync(filename, 'from pysx import pysx\nvalue = pysx(t"""\n    div: "valid"\n""")\n');
  const document = await vscode.workspace.openTextDocument(filename);
  await vscode.languages.setTextDocumentLanguage(document, "python");
  await vscode.window.showTextDocument(document);
  const edit = new vscode.WorkspaceEdit();
  edit.replace(document.uri, new vscode.Range(2, 4, 2, 7), "Pge");
  assert(await vscode.workspace.applyEdit(edit));
  assert(await document.save(), "saved-file trigger");
  let diagnostic;
  // Cold interpreter/provider startup plus strict analysis can exceed 15s on CI.
  // Keep the actual saved-file assertion and the runner's overall deadline.
  await until(() => {
    diagnostic = vscode.languages.getDiagnostics(document.uri).find((item) =>
      item.source === "pysx" && item.message.includes("unknown component 'Pge'"));
    return Boolean(diagnostic);
  }, "saved-file checker diagnostic", 60000);
  assert.equal(diagnostic.range.start.line, 2);
  assert.equal(diagnostic.range.start.character, 4);
  // Closing a tab may retain its text model in VSCode's cache. Changing the
  // language closes the old Python document deterministically and exercises
  // the extension's real onDidCloseTextDocument subscription.
  await vscode.languages.setTextDocumentLanguage(document, "plaintext");
  await vscode.commands.executeCommand("workbench.action.closeAllEditors");
  await until(() => vscode.languages.getDiagnostics(document.uri).every((item) => item.source !== "pysx"), "diagnostic teardown");
  fs.unlinkSync(filename);
  console.log("PYSX EDITOR CASES PASSED: 3 (activation, saved diagnostics, Python document teardown)");
};
