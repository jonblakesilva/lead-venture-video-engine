import {
  readFileSync,
  mkdirSync,
  writeFileSync,
  renameSync,
  existsSync,
  statSync,
} from "node:fs";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import path from "node:path";
const input = process.argv[2],
  jobs = JSON.parse(readFileSync(input, "utf8"));
if (!Array.isArray(jobs) || jobs.length > 10 || !jobs.length)
  throw Error("Expected 1 to 10 jobs");
const names = new Set();
for (const j of jobs) {
  if (!/^[a-zA-Z0-9_-]+$/.test(j.name) || names.has(j.name))
    throw Error("Invalid or duplicate name");
  names.add(j.name);
}
mkdirSync("out", { recursive: true });
const hash = createHash("sha256").update(JSON.stringify(jobs)).digest("hex");
const report = path.join("out", "batch-" + hash.slice(0, 16) + ".json");
const state = existsSync(report)
  ? JSON.parse(readFileSync(report, "utf8"))
  : { hash, jobs: {} };
function save() {
  writeFileSync(report + ".tmp", JSON.stringify(state, null, 2));
  renameSync(report + ".tmp", report);
}
for (const j of jobs) {
  const dest = path.join("out", j.name + ".mp4"),
    tmp = path.join("out", j.name + ".partial.mp4");
  if (
    state.jobs[j.name]?.status === "success" &&
    existsSync(dest) &&
    statSync(dest).size > 0
  )
    continue;
  if (existsSync(dest)) {
    state.jobs[j.name] = {
      status: "conflict",
      message: "Existing output; move it before retry",
    };
    save();
    continue;
  }
  state.jobs[j.name] = { status: "running" };
  save();
  const r = spawnSync(
    process.platform === "win32" ? "npx.cmd" : "npx",
    [
      "remotion",
      "render",
      "src/index.tsx",
      j.composition || "Demo",
      tmp,
      "--props=" + JSON.stringify(j.props || {}),
      "--overwrite",
      ...(process.env.REMOTION_BROWSER_EXECUTABLE
        ? ["--browser-executable=" + process.env.REMOTION_BROWSER_EXECUTABLE]
        : []),
    ],
    { stdio: "inherit", timeout: 1800000 },
  );
  if (r.status === 0 && existsSync(tmp) && statSync(tmp).size > 0) {
    renameSync(tmp, dest);
    state.jobs[j.name] = { status: "success", output: dest };
  } else
    state.jobs[j.name] = {
      status: "failed",
      exitCode: r.status,
      error: r.error?.message || null,
    };
  save();
}
if (Object.values(state.jobs).some((j) => j.status !== "success"))
  process.exitCode = 1;
