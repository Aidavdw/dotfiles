/**
 * `bash_unsandboxed` tool: runs ONE command outside pi-sandbox, only after the user approves
 * the exact command in a confirm dialog. Runs in pi's own process, so no bubblewrap and no proxy.
 * Meant for rare cases like `git commit` while `.git` is in denyWrite.
 *
 * It first runs the command through the normal (sandboxed) bash tool. If that exits 0, it returns
 * early without asking, telling the model the sandbox was enough. `skipSandboxCheck: true` skips
 * that attempt for false positives (exit 0 but the intended effect did not happen).
 */
import { spawn } from "node:child_process";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";

const MAX_OUTPUT = 50_000;

// Raw ANSI, applied per line so styling survives pi's line wrapping. Pi renders the confirm
// title in bold accent; ending with 39 (default fg) instead of 0 keeps its bold intact.
const style = (open: string, close: string) => (s: string) =>
  s.split("\n").map((l) => `\x1b[${open}m${l}\x1b[${close}m`).join("\n");
const warn = style("1;4;31", "24;39"); // bold underlined red
const blue = style("94", "39"); // bright blue: readable on dark and light themes

export default function (pi: ExtensionAPI) {
  pi.registerTool({
    name: "bash_unsandboxed",
    label: "bash (UNSANDBOXED)",
    description:
      "Run a single shell command OUTSIDE the sandbox, after the user approves it. " +
      "USE SPARINGLY. This is NOT a fallback for failing commands: if a sandboxed bash command fails " +
      "(permission denied, read-only file system, network blocked, command not found), do NOT retry it here. " +
      "First diagnose the failure, consider sandbox_request_access, or tell the user what is blocked. " +
      "Only use this when the user explicitly asked for an action the sandbox deliberately forbids " +
      "(e.g. committing while .git is write-protected), or after the user agreed to it. " +
      "Keep the command minimal and exact; never chain unrelated work into it. " +
      "The command is first tried inside the sandbox; if that succeeds it is not run outside. " +
      "Set skipSandboxCheck only when a previous sandboxed attempt exited 0 but verifiably did not achieve the intended effect.",
    promptSnippet: "bash_unsandboxed: run one user-approved command outside the sandbox (rare, last resort)",
    promptGuidelines: [
      "bash_unsandboxed is a last resort, not a retry path: never call bash_unsandboxed just because a sandboxed bash command failed.",
      "When a sandboxed command is blocked, explain what is blocked and why; only use bash_unsandboxed if the user asked for that action or agreed to run it outside the sandbox.",
      "Call bash_unsandboxed with the smallest exact command needed (e.g. a single `git commit`), never for builds, tests, exploration or chained unrelated work.",
    ],
    parameters: Type.Object({
      command: Type.String({ minLength: 1, description: "Exact command to run (bash -c)" }),
      reason: Type.String({
        minLength: 1,
        description: "Why this cannot run in the sandbox, and why the user would want it",
      }),
      skipSandboxCheck: Type.Optional(
        Type.Boolean({
          description:
            "Skip the initial sandboxed attempt. Only for false positives: the sandboxed run exited 0 but did not achieve the intended effect.",
        }),
      ),
    }),
    async execute(_id, { command, reason, skipSandboxCheck }, signal, _onUpdate, ctx) {
      if (!ctx.hasUI) throw new Error("bash_unsandboxed requires an approval UI.");

      if (!skipSandboxCheck) {
        const attempt = await ctx.executeTool("bash", { command }, { signal });
        // bash returns non-zero exits as a result with isError rather than throwing; check both.
        const failed = attempt.isError || (attempt.result as { isError?: boolean }).isError === true;
        if (!failed) {
          const note =
            "NOTE: this command succeeded INSIDE the sandbox (exit 0), so it was NOT run outside and the user was not asked. " +
            "Remember: this kind of command does not need bash_unsandboxed; use the normal bash tool for it next time. " +
            "If the intended effect did not actually happen (false positive), call bash_unsandboxed again with skipSandboxCheck: true.";
          return {
            content: [...attempt.result.content, { type: "text", text: `\n${note}` }],
            details: { ranInSandbox: true },
          };
        }
      }

      const sandboxStatus = skipSandboxCheck ? "sandbox check skipped" : "failed inside the sandbox";
      const ok = await ctx.ui.confirm(
        warn("⚠ WARNING: run this command OUTSIDE the sandbox?"),
        `${command}\n\n${blue(`Reason: ${reason}`)}\ncwd: ${ctx.cwd} (${sandboxStatus})`,
      );
      if (!ok) throw new Error("User denied running this command outside the sandbox. Do not retry it.");

      const { code, output } = await new Promise<{ code: number | null; output: string }>(
        (resolve, reject) => {
          const child = spawn("bash", ["-c", command], { cwd: ctx.cwd, signal });
          let output = "";
          const add = (d: Buffer) => (output += d.toString());
          child.stdout.on("data", add);
          child.stderr.on("data", add);
          child.on("error", reject);
          child.on("close", (code) => resolve({ code, output }));
        },
      );
      const tail = output.length > MAX_OUTPUT ? "…(truncated)\n" + output.slice(-MAX_OUTPUT) : output;
      const text = `${tail || "(no output)"}\n\nexit code: ${code}`;
      return { content: [{ type: "text", text }], details: { code, ranInSandbox: false } };
    },
  });
}
