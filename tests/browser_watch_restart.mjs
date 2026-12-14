import assert from "node:assert/strict";
import {once} from "node:events";
import {cp, mkdtemp, readFile, rm, writeFile} from "node:fs/promises";
import {createServer} from "node:net";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {fileURLToPath} from "node:url";
import playwright from "playwright";
import {spawnCli, signalCli} from "./cli_process.mjs";

const repository = fileURLToPath(new URL("../", import.meta.url));
const directory = await mkdtemp(join(tmpdir(), "pysx-watch-restart-"));
const browser = await playwright[process.env.PYSX_BROWSER_ENGINE].launch();
const pause = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
const listener = createServer();
listener.listen(0, "127.0.0.1");
await once(listener, "listening");
const port = listener.address().port;
await new Promise(resolve => listener.close(resolve));
const base = `http://127.0.0.1:${port}`;
let running = null;
let output = "";

async function start() {
  const child = spawnCli(repository, ["--app",
    "examples.durable_state:app", "--watch", "--port", String(port)], {
    cwd: directory, detached: process.platform !== "win32",
    env: {...process.env, PYSX_STATE_PATH:join(directory, "state.sqlite3")},
    stdio:["ignore", "pipe", "pipe"],
  });
  running = {child, ended:once(child, "exit")};
  const drain = data => { output = (output + data).slice(-20000); };
  child.stdout.on("data", drain); child.stderr.on("data", drain);
  for (let attempt = 0; attempt < 200; attempt++) {
    assert.equal(child.exitCode, null, output);
    try { if ((await fetch(base)).ok) return; } catch {}
    await pause(50);
  }
  throw new Error(`watch server not ready: ${output}`);
}

async function stop() {
  if (!running) return;
  const owned = running; running = null;
  if (owned.child.exitCode === null) signalCli(owned.child, "SIGINT");
  const timer = setTimeout(() => {
    try { signalCli(owned.child, "SIGKILL"); } catch {}
  }, 10000);
  try {
    const [code, signal] = await owned.ended;
    assert.equal(code, 0,
      `watch CLI exited code=${code} signal=${signal} platform=${process.platform}\n${output}`);
  } finally { clearTimeout(timer); }
}

try {
  await cp(join(repository, "examples"), join(directory, "examples"), {
    recursive:true, filter:source => !source.includes("__pycache__"),
  });
  const source = join(directory, "examples", "durable_state.py");
  // Expose the real startup-zero window to polling in every engine.
  let content = (await readFile(source, "utf8")).replace("import asyncio\n",
    "import asyncio\nimport time\ntime.sleep(0.8)\n");
  await writeFile(source, content);
  const context = await browser.newContext();
  const page = await context.newPage();
  const errors = [];
  const sockets = [];
  let stage = "initial-startup";
  let socketId = 0;
  page.on("websocket", socket => {
    const id = ++socketId;
    const note = (event, detail = {}) => {
      sockets.push({time: Date.now(), stage, id, event, ...detail});
      if (sockets.length > 100) sockets.shift();
    };
    note("created");
    socket.on("socketerror", failure => note("error", {error: String(failure)}));
    socket.on("close", () => note("closed"));
  });
  await page.addInitScript(() => {
    window.watchTrace = [];
    window.addEventListener("pysx:connection", event => {
      // retryMs is the decisive field: it separates a client that never retried
      // from one whose next attempt was scheduled past the assertion's budget.
      window.watchTrace.push({
        time: Date.now(), state: event.detail.state, attempt: event.detail.attempt,
        retryMs: event.detail.retryMs,
      });
      if (window.watchTrace.length > 100) window.watchTrace.shift();
    });
  });
  page.on("pageerror", error => {
    errors.push(error.message);
    console.error(`WATCH RESTART PAGE ERROR: ${JSON.stringify({
      name: error.name, message: error.message, stack: error.stack,
      url: page.url(), supervisorRunning: running?.child.exitCode === null,
      stage,
    })}`);
  });
  let failedStatusRequests = 0;
  page.on("requestfailed", request => {
    if (new URL(request.url()).pathname !== "/__pysx_dev__/status" || failedStatusRequests++ >= 10) return;
    console.error(`WATCH RESTART STATUS FAILURE: ${JSON.stringify({
      url: request.url(), failure: request.failure(),
      supervisorRunning: running?.child.exitCode === null,
      stage,
    })}`);
  });
  const status = async () => (await fetch(base + "/__pysx_dev__/status")).json();
  // `start()` already proves the server answers HTTP, so a connect timeout is about
  // what the client did next. Without the socket sequence and the connection-state
  // transitions, a never-attempted reconnect and a refused one look identical.
  const connected = async target => {
    try {
      return await target.waitForFunction(() =>
        document.getElementById("pysx-root")?.dataset.pysxConnection === "connected");
    } catch (error) {
      const supervisor = running ? running.child.exitCode : "stopped";
      let serving = null;
      try { serving = await status(); } catch (failure) { serving = String(failure); }
      const observed = await target.evaluate(() => ({
        connection: document.getElementById("pysx-root")?.dataset.pysxConnection ?? "no-root",
        transitions: window.watchTrace ?? [],
      })).catch(failure => ({unreadable: String(failure)}));
      console.error(`WATCH RESTART CONNECT FAILURE: ${JSON.stringify({
        stage, supervisorExitCode: supervisor, serving, sockets, pageErrors: errors,
        ...observed,
      })}`);

      throw error;
    }
  };
  const count = (target, value) => target.waitForFunction(value =>
    document.getElementById("durable-count").textContent === String(value), value);
  const startup = [];
  page.on("response", async response => {
    if (!response.url().includes("/__pysx_dev__/status")) return;
    try { startup.push(await response.json()); } catch {}
  });
  await start(); await page.goto(base); await connected(page);
  await page.locator("#durable-increment").click(); await count(page, 1);
  await page.locator("#durable-draft").fill("saved before restart");
  await page.waitForFunction(() => document.getElementById("durable-echo").textContent === "saved before restart");

  stage = "notice-presentation";
  const noticeLayout = async () => page.evaluate(() => {
    const box = document.getElementById("pysx-root").getBoundingClientRect();
    return {top: box.top, left: box.left, width: box.width, height: box.height,
      scrollHeight: document.body.scrollHeight, scrollWidth: document.body.scrollWidth};
  });
  const noticeShape = async () => page.evaluate(() => {
    const host = document.getElementById("pysx-connection-notice");
    if (host === null) return null;
    const panel = host.shadowRoot.querySelector(".panel");
    const message = host.shadowRoot.getElementById("pysx-connection-status");
    const retry = host.shadowRoot.querySelector(".retry");
    return {
      inBody: host.parentElement === document.body,
      hostHidden: host.hidden,
      hostPosition: getComputedStyle(host).position,
      hostDisplay: getComputedStyle(host).display,
      lightStatus: document.getElementById("pysx-connection-status") !== null,
      role: message.getAttribute("role"),
      text: message.textContent,
      panelBackground: getComputedStyle(panel).backgroundColor,
      retryHidden: retry.hidden,
    };
  });
  const connectedLayout = await noticeLayout();
  let shape = await noticeShape();
  assert.equal(shape.inBody, true);
  assert.equal(shape.lightStatus, false);
  assert.equal(shape.hostHidden, false);
  assert.equal(shape.hostPosition, "fixed");
  assert.equal(shape.role, "status");
  assert.equal(shape.text, "Connected.");
  assert.equal(shape.retryHidden, true);
  await page.evaluate(() => document.documentElement.style
    .setProperty("--pysx-connection-notice-display", "none"));
  assert.equal((await noticeShape()).hostDisplay, "none");
  assert.deepEqual(await noticeLayout(), connectedLayout);
  await page.evaluate(() => document.documentElement.style
    .removeProperty("--pysx-connection-notice-display"));
  assert.notEqual((await noticeShape()).hostDisplay, "none");
  console.log("  ok  the development notice sits outside the application in a fixed shadow host and suppresses without moving it");

  stage = "notice-parts";
  await page.evaluate(() => {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync("#pysx-connection-notice::part(panel) { background-color: rgb(1, 2, 3); }");
    window.noticeOverride = sheet;
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
  });
  assert.equal((await noticeShape()).panelBackground, "rgb(1, 2, 3)");
  await page.evaluate(() => {
    document.adoptedStyleSheets = document.adoptedStyleSheets
      .filter(sheet => sheet !== window.noticeOverride);
  });
  assert.notEqual((await noticeShape()).panelBackground, "rgb(1, 2, 3)");
  console.log("  ok  an application restyles the notice through its documented shadow part");

  for (let cycle = 0; cycle < 2; cycle++) {
    stage = `restart-${cycle}-stop`;
    const before = await status();
    const setup = await page.locator("#durable-generation").textContent();
    await page.evaluate(() => { window.watchRestartMarker = "original document"; });
    startup.length = 0;
    await stop();
    // Let the closed notification socket enter its ordinary polling fallback.
    await page.waitForFunction(() => document.getElementById("pysx-root").dataset.pysxConnection !== "connected");
    stage = `restart-${cycle}-start`;
    await start();
    await page.waitForFunction(setup =>
      document.getElementById("pysx-root").dataset.pysxConnection === "connected"
      && document.getElementById("durable-generation").textContent !== setup, setup);
    assert.equal(await page.evaluate(() => window.watchRestartMarker), "original document");
    await count(page, cycle + 1);
    assert.equal(await page.locator("#durable-draft").inputValue(), "saved before restart");
    const after = await status();
    assert.equal(after.generation, 1);
    assert.ok(after.instance && before.instance && after.instance !== before.instance);
    assert.ok(startup.some(value => value.generation === 0), "startup-zero status was not observed");
    if (cycle === 0) {
      stage = `restart-${cycle}-edit`;
      content = content.replace('Title: "Durable state"', 'Title: "Edited durable state"');
      await writeFile(source, content);
      try {
        await page.getByRole("heading", {name:"Edited durable state", exact:true}).waitFor();
      } catch (cause) {
        const supervisor = await fetch(base + "/__pysx_dev__/status", {signal: AbortSignal.timeout(3000)})
          .then(response => response.json()).catch(error => ({error: error.message}));
        throw new Error(`watch edit not adopted: ${JSON.stringify({stage, supervisor, output})}`, {cause});
      }
      await connected(page); await count(page, 1);
      assert.equal((await status()).instance, after.instance);
      assert.ok((await status()).generation > 1);
      await page.locator("#durable-increment").click(); await count(page, 2);
    }
  }
  console.log("  ok  actual watch CLI Ctrl+C/restart recovers count and draft without navigating, including startup-zero and advanced old generations");

  stage = "recovered-wording";
  const noticeText = () => page.evaluate(() => document.getElementById("pysx-connection-notice")
    .shadowRoot.getElementById("pysx-connection-status").textContent);
  const recover = async (offline, online) => {
    const setup = await page.locator("#durable-generation").textContent();
    if (online) await online();
    await stop();
    await page.waitForFunction(() =>
      document.getElementById("pysx-root").dataset.pysxConnection !== "connected");
    if (offline) await offline();
    await start();
    await page.waitForFunction(setup =>
      document.getElementById("pysx-root").dataset.pysxConnection === "connected"
      && document.getElementById("durable-generation").textContent !== setup, setup);
    return noticeText();
  };

  assert.equal(await recover(), "Connected. Session state was restored.");
  assert.equal(await page.locator("#durable-draft").inputValue(), "saved before restart");
  console.log("  ok  a recovery that discarded nothing reports restoration without claiming discarded edits");

  assert.equal(await recover(null, () => page.evaluate(() => {
    const field = document.getElementById("durable-draft");
    field.focus();
    field.dispatchEvent(new CompositionEvent("compositionstart", {bubbles: true}));
  })), "Connected. Session state was restored.");
  assert.equal(await page.locator("#durable-draft").inputValue(), "saved before restart");
  console.log("  ok  an in-progress composition whose value survives recovery is not reported as discarded");

  assert.equal(await recover(() => page.evaluate(() => {
    const field = document.getElementById("durable-draft");
    field.focus();
    field.value = "unsent offline draft";
    field.dispatchEvent(new Event("input", {bubbles: true}));
  })), "Connected. Session state was restored. Uncommitted edits were discarded.");
  assert.equal(await page.locator("#durable-draft").inputValue(), "saved before restart");
  console.log("  ok  an unsent offline edit that recovery overwrote is reported as discarded");

  const other = await context.newPage();
  stage = "fresh-tab-and-refresh";
  await other.goto(base); await connected(other); await count(other, 0);
  await other.reload(); await connected(other); await count(other, 0);
  await count(page, 2);
  assert.equal(await page.locator("#durable-draft").inputValue(), "saved before restart");
  console.log("  ok  refresh and same-cookie new tabs start independent sessions after recovery");

  const beforeFresh = await status();
  stage = "incompatible-identity-reload";
  content = content.replace('application="durable-example"', 'application="different-example"');
  await writeFile(source, content);
  await count(page, 0); await connected(page);
  await page.waitForFunction(() => window.watchRestartMarker === undefined);
  await connected(page);
  const afterFresh = await status();
  assert.equal(afterFresh.instance, beforeFresh.instance);
  assert.equal(afterFresh.fresh_generation, afterFresh.generation);
  assert.ok(afterFresh.generation > beforeFresh.generation);
  assert.equal(await page.locator("#durable-draft").inputValue(), "My saved draft");
  // The reloaded document attaches as an ordinary new page, so the notice makes
  // no restoration claim at all.
  assert.equal(await noticeText(), "Connected.");
  assert.deepEqual(errors, []);
  console.log("  ok  intentional incompatible identity changes in the same supervisor still reload and reset");

  stage = "notice-dismissal";
  await page.locator("#durable-draft").focus();
  await page.evaluate(() => document.getElementById("pysx-connection-notice")
    .shadowRoot.querySelector(".dismiss").focus());
  await page.keyboard.press("Enter");
  assert.equal(await noticeShape().then(value => value.hostHidden), true);
  assert.equal(await page.evaluate(() =>
    document.activeElement === document.getElementById("durable-draft")), true);
  console.log("  ok  keyboard dismissal hides the notice and returns focus to the application");

  stage = "notice-retry";
  await stop();
  await page.waitForFunction(() => document.getElementById("pysx-root").dataset.pysxConnection !== "connected");
  await page.waitForFunction(() => document.getElementById("pysx-connection-notice").hidden === false);
  assert.equal(await noticeShape().then(value => value.text),
    "Disconnected. Reconnecting; offline edits are rejected.");
  console.log("  ok  a new connection-state transition restores a dismissed notice");
  await page.waitForFunction(() =>
    document.getElementById("pysx-root").dataset.pysxConnection === "disconnected",
    null, {timeout: 120000});
  assert.equal(await noticeShape().then(value => value.retryHidden), false);
  await page.evaluate(() => document.getElementById("pysx-connection-notice")
    .shadowRoot.querySelector(".retry").click());
  await page.waitForFunction(() =>
    document.getElementById("pysx-root").dataset.pysxConnection === "reconnecting");
  await start();
  await connected(page);
  assert.equal(await noticeShape().then(value => value.retryHidden), true);
  console.log("  ok  retry stays available while disconnected and reconnects from the notice");

  assert.deepEqual(errors, []);
  await context.close();
  console.log("WATCH RESTART BROWSER PASSED");
} finally {
  try { await stop(); } finally {
    await browser.close(); await rm(directory, {recursive:true, force:true});
  }
}
