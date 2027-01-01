// Rulestop for OpenClaw. It holds no check of its own: each hook asks scripts/adapt.py, which runs the same
// checks as in every other tool. connect.py writes this plugin's lines into OpenClaw's config.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";

const NO_RUN = "Action stopped: the check could not run. What to do: tell the person.";
const LATE = "Action stopped: the check did not answer in time. What to do: try it once more, then tell the person.";
const MOVED = "Action stopped: this project seems to have moved or been renamed since it was connected to " +
  "OpenClaw: OpenClaw's own settings still name the old path. What to do: run, from its new place: " +
  "python3 path/to/rulestop/scripts/connect.py openclaw";
// OpenClaw gives a hook 15 seconds; the check answers by itself after 9, and this is the last word before theirs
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
  return !!root && existsSync(path.join(root, ".rulestop", "state", "connect-elsewhere", "openclaw.json"));
};

export default {
  id: "rulestop",
  name: "Rulestop",
  description: "Asks Rulestop's checks before an action and before a reply ends.",
  register(api) {
    const settings = api.pluginConfig ?? {};

    const workspace = (ctx) =>
      ctx.workspaceDir ?? api.runtime?.agent?.resolveAgentWorkspaceDir?.(api.config, ctx.agentId ?? "main");

    // the connected project the action is in; an action elsewhere is checked by the first one's rules, unless
    // this very folder was itself connected before: then its own rules may not be skipped for another's
    const projectOf = (cwd) => {
      const found = (settings.projects ?? []).find((p) => inside(p, cwd));
      if (found) return found;
      if (connectedElsewhere(cwd)) throw new Error(MOVED);
      return settings.projects?.[0];
    };

    // started beside the plugin, never with a synchronous call: nothing could cut that off
    const ask = (event, data, cwd) =>
      new Promise((resolve, reject) => {
        let project;
        try {
          project = projectOf(cwd);
        } catch (error) {
          return reject(error);
        }
        const child = spawn(settings.python, ["-BEsS", settings.script, "openclaw", event, "--project", project], {
          stdio: ["pipe", "pipe", "ignore"],
          windowsHide: true,
          detached: process.platform !== "win32", // its own group, so the checks it started go with it
        });
        let said = "";
        const stop = () => {
          try {
            if (process.platform !== "win32" && child.pid) process.kill(-child.pid, "SIGKILL");
            else child.kill("SIGKILL");
          } catch {
            // already gone
          }
          child.stdout.destroy();
        };
        const late = setTimeout(() => {
          stop();
          reject(Object.assign(new Error("late"), { late: true }));
        }, LIMIT_MS);
        const fail = (error) => {
          clearTimeout(late);
          reject(error);
        };
        child.on("error", fail);
        child.stdout.setEncoding("utf8");
        child.stdout.on("data", (text) => (said += text));
        child.stdin.on("error", () => {});
        child.on("close", (code) => {
          if (code !== 0) return fail(new Error("the check ended with " + code));
          try {
            const out = JSON.parse(said);
            clearTimeout(late);
            resolve(out);
          } catch (error) {
            fail(error);
          }
        });
        child.stdin.end(JSON.stringify(data));
      });

    const decide = async (event, ctx) => {
      const base = workspace(ctx) ?? settings.projects?.[0];
      const cwd = path.resolve(base, String(event.params?.workdir ?? "."));
      const out = await ask(
        "pre",
        { sessionId: ctx.sessionId, cwd: base, toolName: event.toolName, toolKind: event.toolKind, params: event.params },
        cwd,
      );
      if (out.allow === true) return undefined;
      if (typeof out.ask === "string") {
        return {
          requireApproval: {
            title: "Rulestop asks before this action",
            description: out.ask.slice(0, 512),
            severity: "warning",
            allowedDecisions: ["allow-once", "deny"],
          },
        };
      }
      return { block: true, blockReason: out.block && out.reason ? out.reason : NO_RUN };
    };

    // only {"allow": true} lets an action through: anything else, and anything that goes wrong, stops it
    api.on("before_tool_call", async (event, ctx) => {
      try {
        return await decide(event, ctx);
      } catch (error) {
        return { block: true, blockReason: error?.late ? LATE : error?.message === MOVED ? MOVED : NO_RUN };
      }
    });

    // what ran is kept for the check on the reply; an error here holds nothing up
    api.on("after_tool_call", async (event, ctx) => {
      try {
        const base = workspace(ctx) ?? settings.projects?.[0];
        const details = event.result?.details;
        await ask(
          "post",
          {
            sessionId: ctx.sessionId,
            cwd: base,
            toolName: event.toolName,
            toolKind: event.toolKind,
            params: event.params,
            error: event.error,
            // only what says how it ended: never what a command printed or a file held
            result: { isError: event.result?.isError, details: { exitCode: details?.exitCode, status: details?.status } },
          },
          path.resolve(base, String(event.params?.workdir ?? ".")),
        );
      } catch {
        // the record misses one line, so a later report of it counts as not proven
      }
    });

    // a finished reply: sent back for one more pass when a check says so, never held up by an error
    api.on("before_agent_finalize", async (event, ctx) => {
      try {
        const cwd = event.cwd ?? workspace(ctx) ?? settings.projects?.[0];
        const out = await ask(
          "stop",
          {
            sessionId: event.sessionId,
            cwd,
            stopHookActive: event.stopHookActive,
            lastAssistantMessage: event.lastAssistantMessage,
          },
          cwd,
        );
        if (!out.revise) return undefined;
        return {
          action: "revise",
          reason: out.revise,
          retry: { instruction: out.revise, idempotencyKey: "rulestop", maxAttempts: 2 },
        };
      } catch {
        return undefined;
      }
    });
  },
};
