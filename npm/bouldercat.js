#!/usr/bin/env node
// The command 'bouldercat' of the npm package. It finds Python and hands everything over to the file 'bouldercat'.
"use strict";

const { spawn, spawnSync } = require("node:child_process");
const os = require("node:os");
const path = require("node:path");

const windows = process.platform === "win32";

function python() {
  const newer = [14, 13, 12, 11, 10].map((n) => [`python3.${n}`]);
  const usual = windows ? [["py", "-3"], ["python"], ["python3"]] : [["python3"], ["python"], ...newer];
  const own = process.env.BOULDERCAT_PYTHON;
  return (own ? [[own]] : usual).find(([program, ...first]) => {
    const test = "import sys; sys.exit(sys.version_info < (3, 10))";
    return spawnSync(program, [...first, "-c", test], { stdio: "ignore", windowsHide: true }).status === 0;
  });
}

// Not in the package, because npm throws its folder away with every update, and it is often not writable.
function home() {
  if (windows) return path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), "AppData", "Local"), "bouldercat");
  if (process.platform === "darwin") return path.join(os.homedir(), "Library", "Application Support", "bouldercat");
  return path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), ".local", "share"), "bouldercat");
}

const given = process.argv.slice(2);
const found = python();
if (!found) {
  const message = "Python 3.10 or newer was not found.";
  const hint = "Install it from python.org or with your package manager, or set BOULDERCAT_PYTHON to its path.";
  if (given[0] === "mcp") console.error(`${message} ${hint}`); // Standard output is for the protocol.
  else if (given.includes("--text")) console.log(`error: ${message} [python_missing]\n  hint: ${hint}`);
  else console.log(JSON.stringify({ ok: false, command: given[0] || "", data: {}, problems: [{ severity: "error", code: "python_missing", message, hint }], next: [] }, null, 1));
  process.exitCode = 3;
} else {
  const child = spawn(found[0], [...found.slice(1), path.join(__dirname, "..", "bouldercat"), ...given], {
    stdio: "inherit",
    env: {
      ...process.env,
      BOULDERCAT_HOME: process.env.BOULDERCAT_HOME || home(),
      BOULDERCAT_COMMAND: process.env.npm_command === "exec" ? "npx bouldercat" : "bouldercat",
    },
  });
  // Python stops its games before it ends, so wait for it. Ctrl+C reaches it without help.
  process.on("SIGINT", () => {});
  for (const name of ["SIGTERM", "SIGHUP"]) process.on(name, () => child.kill(name));
  child.on("error", (e) => {
    console.error(`Python didn't start: ${e.message}`);
    process.exitCode = 3;
  });
  child.on("exit", (code, signal) => {
    process.exitCode = code ?? 128 + (os.constants.signals[signal] || 0);
  });
}
