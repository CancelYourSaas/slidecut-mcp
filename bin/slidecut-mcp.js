#!/usr/bin/env node
"use strict";
// Runs the bundled Python server through uv. stdout belongs to the MCP channel: only the child writes to it.
const { spawn, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const probe = spawnSync("uvx", ["--version"], { stdio: "ignore" });
if (probe.error || probe.status !== 0) {
  console.error(
    [
      "slidecut-mcp needs uv (https://docs.astral.sh/uv/), which was not found on PATH.",
      "Install it, then restart your MCP client:",
      "  macOS / Linux: curl -LsSf https://astral.sh/uv/install.sh | sh",
      '  Windows:       powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"',
    ].join("\n")
  );
  process.exit(1);
}

// uv builds the project in place (build/ and *.egg-info), which fails in a read-only install such as a global
// node_modules. So run from a per-user copy of the Python source, made once per version.
const pkgRoot = path.join(__dirname, "..");
const version = require(path.join(pkgRoot, "package.json")).version;
const cacheBase = process.env.LOCALAPPDATA || process.env.XDG_CACHE_HOME || path.join(os.homedir(), ".cache");
const root = path.join(cacheBase, "cancelyoursaas", `slidecut-mcp-${version}`);
if (!fs.existsSync(path.join(root, "pyproject.toml"))) {
  try {
    const tmp = `${root}.tmp-${process.pid}`;
    fs.rmSync(tmp, { recursive: true, force: true });
    fs.mkdirSync(tmp, { recursive: true });
    for (const f of ["pyproject.toml", "README.md", "LICENSE"]) fs.copyFileSync(path.join(pkgRoot, f), path.join(tmp, f));
    fs.cpSync(path.join(pkgRoot, "slidecut"), path.join(tmp, "slidecut"), {
      recursive: true,
      filter: (src) => path.basename(src) !== "__pycache__",
    });
    try {
      fs.renameSync(tmp, root); // atomic; if another first start won the race, keep theirs
    } catch (e) {
      fs.rmSync(tmp, { recursive: true, force: true });
      if (!fs.existsSync(path.join(root, "pyproject.toml"))) throw e;
    }
  } catch (e) {
    console.error(`slidecut-mcp: could not prepare ${root}: ${e.message}`);
    process.exit(1);
  }
}

const child = spawn("uvx", ["--quiet", "--from", root, "slidecut-mcp", ...process.argv.slice(2)], {
  stdio: "inherit",
});

for (const sig of ["SIGINT", "SIGTERM"]) {
  process.on(sig, () => child.kill(sig));
}
child.on("error", (e) => {
  console.error(`slidecut-mcp: could not start uvx: ${e.message}`);
  process.exit(1);
});
child.on("exit", (code, signal) => {
  process.exit(code === null ? (signal ? 128 + (require("node:os").constants.signals[signal] || 0) : 1) : code);
});
