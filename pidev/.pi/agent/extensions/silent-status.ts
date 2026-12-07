/**
 * Status for pi-compact-tools' silent mode: while the agent runs, two lines above
 * the editor show what it is thinking and the tool it last started, e.g.
 *   I'm checking which commands are groupable.
 *    ⦁ bash rg foo src/  (+1)
 * Long commands wrap like compact-tools rows (max 2 lines, always padded to 2). Zero lines when idle or when silent mode is off. Never touches zentui.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { truncateToWidth, wrapTextWithAnsi } from "@earendil-works/pi-tui";

/** Same geometry as compact-tools rows: ` ⦁ name args`, wrapped under a ` │ ` rail. */
const PAD = 3;
const MAX_TOOL_LINES = 2;

// Read-only peek at pi-compact-tools' shared state (compact-tools-silent.ts).
// shortcut: relies on an internal key; if it is renamed the lines just never show.
const SILENT_KEY = Symbol.for("pi-compact-tools.silent.state");
const isSilent = () => {
  const s = (globalThis as any)[SILENT_KEY];
  return !!(s?.active && s?.enabled);
};

const firstLine = (text: string) => text.split("\n").find((l) => l.trim())?.trim() ?? "";

/** `**Heading**` if the provider sends one, else the first sentence of the first line. */
export function summarize(text: string): string {
  const line = firstLine(text);
  const heading = line.match(/^\*\*(.+?)\*\*/);
  if (heading) return heading[1]!.trim();
  return line.match(/^.*?[.!?](?=\s|$)/)?.[0] ?? line;
}

/** Tool name plus the first line of its main argument. */
export function describe(toolName: string, args: Record<string, unknown> = {}): { name: string; arg: string } {
  const main = args.command ?? args.path ?? args.file_path ?? args.pattern ?? args.query ?? args.url
    ?? Object.values(args).find((v) => typeof v === "string");
  return { name: toolName, arg: typeof main === "string" ? firstLine(main) : "" };
}

export default function (pi: ExtensionAPI) {
  let running = false;
  let description = "";
  let shown: { id: string; name: string; arg: string } | undefined;
  const calls = new Map<string, { name: string; arg: string; parent?: string }>();
  let repaint = () => {};

  const reset = () => {
    description = "";
    shown = undefined;
    calls.clear();
  };

  pi.on("session_start", (_event, ctx) => {
    if (ctx.mode !== "tui") return;
    ctx.ui.setWidget("silent-status", (tui, theme) => {
      repaint = () => tui.requestRender();
      return {
        render(width: number): string[] {
          if (!running || !isSilent()) return [];
          const lines = [" ".repeat(PAD) + truncateToWidth(theme.fg("dim", theme.italic(description)), Math.max(1, width - 2 * PAD))];
          if (shown) {
            // A codemode script running inner calls is not counted next to them.
            const parents = new Set([...calls.values()].map((c) => c.parent));
            const others = [...calls.keys()].filter((id) => id !== shown!.id && !parents.has(id)).length;
            const text = `${theme.fg("toolTitle", theme.bold(shown.name))} ${theme.fg("toolOutput", shown.arg)}`
              + (others ? theme.fg("dim", `  (+${others})`) : "");
            const wrapped = wrapTextWithAnsi(text, Math.max(1, width - PAD));
            if (wrapped.length > MAX_TOOL_LINES) {
              wrapped.length = MAX_TOOL_LINES;
              wrapped[MAX_TOOL_LINES - 1] = truncateToWidth(wrapped[MAX_TOOL_LINES - 1]!, Math.max(1, width - PAD - 2), "") + " …";
            }
            wrapped.forEach((line, i) => lines.push((i === 0 ? ` ${theme.fg("muted", "⦁")} ` : theme.fg("dim", " │ ")) + line));
          }
          // Constant height so the editor never jumps: description + MAX_TOOL_LINES.
          while (lines.length < 1 + MAX_TOOL_LINES) lines.push("");
          return lines.map((line) => truncateToWidth(line, width));
        },
        invalidate() {},
      };
    });
  });

  pi.on("agent_start", () => {
    reset();
    running = true;
    repaint();
  });

  // agent_end can be followed by retries or compaction; settled means really done.
  pi.on("agent_settled", () => {
    reset();
    running = false;
    repaint();
  });

  pi.on("message_update", (event) => {
    const msg = event.message as any;
    if (msg?.role !== "assistant" || !Array.isArray(msg.content)) return;
    for (let i = msg.content.length - 1; i >= 0; i--) {
      const c = msg.content[i];
      const text = c?.type === "thinking" ? c.thinking : c?.type === "text" ? c.text : undefined;
      if (typeof text === "string" && text.trim()) {
        const next = summarize(text);
        if (next !== description) {
          description = next;
          repaint();
        }
        return;
      }
    }
  });

  pi.on("tool_execution_start", (event) => {
    const call = { ...describe(event.toolName, event.args as Record<string, unknown>), parent: event.parentToolCallId };
    calls.set(event.toolCallId, call);
    shown = { id: event.toolCallId, ...call };
    repaint();
  });

  pi.on("tool_execution_end", (event) => {
    calls.delete(event.toolCallId);
    repaint();
  });
}
