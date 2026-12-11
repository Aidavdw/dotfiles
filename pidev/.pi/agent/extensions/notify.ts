/**
 * Desktop notifications (notify-send) when pi needs you, ported from claude-notify.sh.
 * - Finished: haiku writes a one-line body (fallback: truncated last reply). Esc-aborts are skipped.
 * - Failed: the provider error. Needs input: the dialog title.
 * - One notification per session; closed when you send new text or answer the dialog.
 * - Skipped while this session's terminal is the focused niri window; clicking focuses it.
 * Interactive sessions only, so subagents and `pi -p` stay quiet.
 */
import { execFile, spawn } from "node:child_process";
import { readFileSync } from "node:fs";
import { basename } from "node:path";
import { promisify, stripVTControlCharacters } from "node:util";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";

const run = promisify(execFile);
const SUMMARY_MODEL = ["anthropic", "claude-haiku-4-5"] as const;
const SUMMARY_TIMEOUT_MS = 8000;
const BRANCH_ICON = "\uec6f";

type Kind = "finished" | "failed" | "input";
const STYLE: Record<Kind, { urgency: string; icon: string }> = {
  finished: { urgency: "critical", icon: "object-select-symbolic" }, // checkmark; critical = sticky (swaync timeout-critical: 0)
  failed: { urgency: "critical", icon: "dialog-error-symbolic" },
  input: { urgency: "critical", icon: "dialog-question-symbolic" },
};

const SYSTEM_PROMPT = `You write desktop notifications about what a coding agent just did.
Reply with one line of at most 12 words and nothing else, no markdown:
what was done, or what the user must do next`;

/** Markdown -> one short plain line (drops code blocks and headings, strips markup). */
function plain(text: string, max = 200): string {
  return text
    .replace(/```[\s\S]*?(```|$)/g, " ")
    .replace(/^#.*$/gm, " ")
    .replace(/^\s*[-*] +/gm, "")
    .replace(/\*\*|__|`/g, "")
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, max);
}

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const textOf = (content: unknown): string =>
  typeof content === "string"
    ? content
    : Array.isArray(content)
      ? content.filter((c) => c?.type === "text").map((c) => c.text).join("\n")
      : "";

/** PID of the terminal emulator hosting pi: walk up the process tree. */
function terminalPid(): number | undefined {
  let pid = process.ppid;
  while (pid > 1) {
    try {
      if (/^(alacritty|kitty|ghostty|foot|wezterm-gui)$/.test(readFileSync(`/proc/${pid}/comm`, "utf8").trim())) return pid;
      // stat is "pid (comm) state ppid ..."; comm may contain spaces, so split after the last ")".
      pid = Number(readFileSync(`/proc/${pid}/stat`, "utf8").replace(/^.*\) /s, "").split(" ")[1]);
    } catch {
      return undefined;
    }
  }
}

async function niriJson(...args: string[]): Promise<any> {
  if (!process.env.NIRI_SOCKET) return undefined;
  try {
    return JSON.parse((await run("niri", ["msg", "--json", ...args])).stdout);
  } catch {
    return undefined;
  }
}

async function focusTerminal(pid: number) {
  const win = ((await niriJson("windows")) ?? []).find((w: any) => w.pid === pid);
  if (win) await run("niri", ["msg", "action", "focus-window", "--id", String(win.id)]).catch(() => {});
}

async function heading(cwd: string): Promise<string> {
  const project = basename(cwd);
  const git = (...args: string[]) => run("git", ["-C", cwd, ...args]).then((r) => r.stdout.trim(), () => "");
  const branch = (await git("branch", "--show-current")) || (await git("rev-parse", "--short", "HEAD"));
  return project.charAt(0).toUpperCase() + project.slice(1) + (branch ? `  ${BRANCH_ICON} ${branch}` : "");
}

async function summarize(ctx: ExtensionContext, prompt: string, reply: string): Promise<string> {
  const fallback = plain(reply);
  const model = ctx.modelRegistry.find(...SUMMARY_MODEL);
  if (!model) return fallback;
  try {
    const msg = await ctx.modelRegistry.complete(model, {
      systemPrompt: SYSTEM_PROMPT,
      messages: [{
        role: "user",
        content: `User asked:\n${prompt.slice(0, 2000)}\n\nAgent's final reply:\n${reply.slice(0, 2000)}`,
        timestamp: Date.now(),
      }],
    }, { maxTokens: 60, signal: AbortSignal.timeout(SUMMARY_TIMEOUT_MS) });
    return (msg.stopReason !== "error" && plain(textOf(msg.content))) || fallback;
  } catch {
    return fallback;
  }
}

export default function (pi: ExtensionAPI) {
  const term = terminalPid();
  let notificationId: string | undefined;
  let generation = 0; // bumped on dismiss, so a slow summary can't resurrect a dismissed notification
  let lastPrompt = "";
  let lastReply: any;

  const dismiss = () => {
    generation++;
    if (!notificationId) return;
    spawn("gdbus", ["call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications",
      "--method", "org.freedesktop.Notifications.CloseNotification", notificationId], { stdio: "ignore" }).on("error", () => {});
    notificationId = undefined;
  };

  async function notify(ctx: ExtensionContext, kind: Kind, makeText: () => Promise<{ title: string; body: string }>) {
    if (ctx.mode !== "tui") return;
    const gen = ++generation;
    const [{ title, body }, head, focused] = await Promise.all([makeText(), heading(ctx.cwd), niriJson("focused-window")]);
    if (gen !== generation) return; // dismissed (new input / dialog answered) meanwhile
    if (term && focused?.pid === term) return; // you're already looking at it
    dismiss(); // one notification per session
    const mine = ++generation;
    const { urgency, icon } = STYLE[kind];
    // -A implies --wait: first stdout line is the id, a later "default" means it was clicked.
    const child = spawn("notify-send", ["-p", "-a", "pi", "-u", urgency, "-i", icon,
      "-A", "default=Focus terminal", `${head} · ${title}`, escape(body)], { stdio: ["ignore", "pipe", "ignore"] });
    child.on("error", () => {});
    let first = true;
    child.stdout.setEncoding("utf8").on("data", (chunk: string) => {
      for (const line of chunk.split("\n").filter(Boolean)) {
        if (first) {
          first = false;
          if (mine === generation) notificationId = line;
        } else if (line === "default" && term) void focusTerminal(term);
      }
    });
  }

  pi.on("input", (event) => {
    lastPrompt = event.text;
    dismiss();
  });

  pi.on("agent_end", (event) => {
    for (const m of event.messages as any[]) {
      if (m.role === "assistant") lastReply = m;
      else if (m.role === "user" && textOf(m.content)) lastPrompt = textOf(m.content);
    }
  });

  pi.on("agent_settled", (event, ctx) => {
    const reply = lastReply;
    lastReply = undefined;
    if (event.aborted || !reply || reply.stopReason === "aborted") return;
    const text = textOf(reply.content);
    if (reply.stopReason === "error") {
      void notify(ctx, "failed", async () => ({ title: "Failed", body: plain(reply.errorMessage || text) }));
    } else if (text.trim()) {
      const prompt = lastPrompt;
      void notify(ctx, "finished", async () => ({ title: "Finished", body: await summarize(ctx, prompt, text) }));
    }
  });

  pi.on("ui_prompt_start", (event, ctx) => {
    void notify(ctx, "input", async () => ({ title: "Needs input", body: stripVTControlCharacters(event.title ?? "") })); // titles may carry ANSI colours
  });

  pi.on("ui_prompt_end", () => dismiss());
  pi.on("session_shutdown", () => dismiss());
}
