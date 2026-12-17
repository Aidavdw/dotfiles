/**
 * Session topic: haiku keeps the session name (shown by zentui, the terminal title, /resume
 * and notify.ts) in sync with what the conversation is about.
 * - Named from your first prompt as soon as you send it, so the first notification has it.
 * - Re-checked every RECHECK_TURNS completed turns; haiku keeps the name unless the topic moved.
 * - A name you set with /name locks it: anything that differs from the last auto name
 *   (persisted as a custom entry) is treated as manual. Clearing the name re-enables it.
 * Interactive sessions only, so subagents and `pi -p` stay unnamed.
 */
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";

const MODEL = ["anthropic", "claude-haiku-4-5"] as const;
const TIMEOUT_MS = 8000;
const RECHECK_TURNS = 4;
const ENTRY = "session-topic";

const SYSTEM_PROMPT = `You name coding-agent conversations by their topic.
Reply with a title of at most 8 words in Title Case and nothing else: no quotes, no markdown, no trailing period.
If a current title is given and still fits the conversation, reply with it unchanged.`;

const textOf = (content: unknown): string =>
  Array.isArray(content) ? content.filter((c) => c?.type === "text").map((c) => c.text).join("\n") : String(content ?? "");

/** One clean line of at most 8 words, or "" if the model gave nothing usable. */
export function clean(text: string): string {
  return text.split("\n").find((l) => l.trim())?.replace(/[*_`#"]/g, "").replace(/\.$/, "").trim()
    .split(/\s+/).slice(0, 8).join(" ") ?? "";
}

export default function (pi: ExtensionAPI) {
  const prompts: string[] = [];
  let turns = 0;
  let busy = false;

  const lastAuto = (ctx: ExtensionContext): string | undefined =>
    (ctx.sessionManager.getEntries() as any[]).findLast((e) => e.type === "custom" && e.customType === ENTRY)?.data?.name;

  async function retitle(ctx: ExtensionContext) {
    const current = pi.getSessionName();
    if (busy || ctx.mode !== "tui" || !prompts.length) return;
    if (current && current !== lastAuto(ctx)) return; // manual /name: locked
    const model = ctx.modelRegistry.find(...MODEL);
    if (!model) return;
    busy = true;
    try {
      const recent = prompts.slice(-6).map((p) => `- ${p.slice(0, 600)}`).join("\n");
      const msg = await ctx.modelRegistry.complete(model, {
        systemPrompt: SYSTEM_PROMPT,
        messages: [{
          role: "user",
          content: `${current ? `Current title: ${current}\n\n` : ""}User's recent prompts, oldest first:\n${recent}`,
          timestamp: Date.now(),
        }],
      }, { maxTokens: 40, signal: AbortSignal.timeout(TIMEOUT_MS) });
      const name = msg.stopReason === "error" ? "" : clean(textOf(msg.content));
      // Re-read: you may have run /name while haiku was thinking.
      if (!name || name === current || pi.getSessionName() !== current) return;
      pi.setSessionName(name);
      pi.appendEntry(ENTRY, { name: pi.getSessionName() }); // stored normalized, for the lock check
    } catch {
      // keep the old name
    } finally {
      busy = false;
    }
  }

  pi.on("session_start", () => {
    prompts.length = 0;
    turns = 0;
  });

  pi.on("input", (event, ctx) => {
    if (!event.text.trim()) return;
    prompts.push(event.text);
    if (!pi.getSessionName()) void retitle(ctx);
  });

  pi.on("agent_settled", (event, ctx) => {
    if (event.aborted) return;
    if (++turns % RECHECK_TURNS === 0) void retitle(ctx);
  });
}
