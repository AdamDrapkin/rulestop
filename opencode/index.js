// Rulestop for OpenCode. It holds no check of its own: each hook asks scripts/adapt.py, which runs the same
// checks as in every other tool. connect.py copies this file, with settings.json beside it, into OpenCode's
// plugins folder. OpenCode leaves out a plugin whose setup throws, and then every action runs: so setup does
// nothing that can fail, and everything else happens inside a hook, where a throw stops the action.
import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const NO_RUN = "Action stopped: the check could not run. What to do: tell the person.";
const LATE = "Action stopped: the check did not answer in time. What to do: try it once more, then tell the person.";
const MOVED = "Action stopped: this project seems to have moved or been renamed since it was connected to " +
  "OpenCode: OpenCode's own settings still name the old path. What to do: run, from its new place: " +
  "python3 path/to/rulestop/scripts/connect.py opencode";
// OpenCode has no time limit of its own on a hook; the check answers by itself after 9
const LIMIT_MS = 12000;

const inside = (folder, dir) => dir === folder || dir.startsWith(folder + path.sep);

// self contained, a copy of lib.project()'s own climb: this file imports nothing from scripts/
const projectRootOf = (dir) => {
  let here = dir;
  for (;;) {
    if (existsSync(path.join(here, ".rulestop"))) return here;
    const up = path.dirname(here);
    if (up === here) return null;
    here = up;
  }
};
const connectedElsewhere = (cwd) => {
  const root = projectRootOf(cwd);
  return !!root && existsSync(path.join(root, ".rulestop", "state", "connect-elsewhere", "opencode.json"));
};

const ask = (event, data, cwd) =>
  new Promise((resolve, reject) => {
    const settings = JSON.parse(
      readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "settings.json"), "utf8"),
    );
    // the connected project the action is in; an action elsewhere is checked by the first one's rules, unless
    // this very folder was itself connected before: then its own rules may not be skipped for another's
    const found = settings.projects.find((p) => inside(p, cwd));
    if (!found && connectedElsewhere(cwd)) return reject(new Error(MOVED));
    const project = found ?? settings.projects[0];
    const child = spawn(settings.python, ["-BEsS", settings.script, "opencode", event, "--project", project], {
      stdio: ["pipe", "pipe", "ignore"],
      windowsHide: true,
      detached: process.platform !== "win32", // its own group, so the checks it started go with it
    });
    let said = "";
    const late = setTimeout(() => {
      try {
        if (process.platform !== "win32" && child.pid) process.kill(-child.pid, "SIGKILL");
        else child.kill("SIGKILL");
      } catch {
        // already gone
      }
      child.stdout.destroy();
      reject(new Error(LATE));
    }, LIMIT_MS);
    const fail = () => {
      clearTimeout(late);
      reject(new Error(NO_RUN));
    };
    child.on("error", fail);
    child.stdout.setEncoding("utf8");
    child.stdout.on("data", (text) => (said += text));
    child.stdin.on("error", () => {});
    child.on("close", (code) => {
      if (code !== 0) return fail();
      try {
        const out = JSON.parse(said);
        clearTimeout(late);
        resolve(out);
      } catch {
        fail();
      }
    });
    child.stdin.end(JSON.stringify(data));
  });

export default {
  id: "rulestop",
  async setup(ctx) {
    const base = () => ctx.location.directory;
    const where = (input) => path.resolve(base(), String(input?.workdir ?? "."));

    // only {"allow": true} lets an action through: anything else, and anything that goes wrong, stops it
    await ctx.tool.hook("execute.before", async (event) => {
      let out;
      try {
        out = await ask(
          "pre",
          { sessionId: event.sessionID, cwd: base(), toolName: event.tool, params: event.input },
          where(event.input),
        );
      } catch (error) {
        throw new Error(error?.message === LATE ? LATE : error?.message === MOVED ? MOVED : NO_RUN);
      }
      if (out?.allow !== true) throw new Error(out?.block && out.reason ? String(out.reason) : NO_RUN);
    });

    // what ran is kept for the honest-reports record; an error here holds nothing up
    await ctx.tool.hook("execute.after", async (event) => {
      try {
        await ask(
          "post",
          {
            sessionId: event.sessionID,
            cwd: base(),
            toolName: event.tool,
            params: event.input,
            // only how it ended: never what a command printed or a file held
            result: { status: event.status, exitCode: event.result?.metadata?.exit ?? event.result?.output?.exitCode },
          },
          where(event.input),
        );
      } catch {
        // the record misses one line, so a later report of it counts as not proven
      }
    });
  },
};
