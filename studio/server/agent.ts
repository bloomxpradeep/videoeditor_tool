// Runs one editor turn through the Claude Agent SDK (the same engine as Claude Code in the terminal) and turns its
// stream into ChatEvents. AskUserQuestion and permission prompts are parked as promises until the browser answers.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { query, type CanUseTool, type McpServerConfig, type Query, type SDKMessage, type SDKUserMessage } from '@anthropic-ai/claude-agent-sdk';
import { appendEvent, saveJob } from './jobs.js';
import { isInside, settingsFile, studioRoot } from './paths.js';
import { refreshAccount } from './claudeAuth.js';
import { clientPrompt } from './clients.js';
import type { ChatEvent, JobMeta, JobStatus, ModelOption, Question } from './protocol.js';

// The model every job runs on, picked in the sidebar (e.g. Sonnet when Opus usage runs out). Saved so it survives
// restarts; STUDIO_MODEL only sets the starting default.
export const MODELS: ModelOption[] = [
  { id: 'claude-opus-5-6', label: 'Opus 5.6' },
  { id: 'claude-opus-5-5', label: 'Opus 5.5' },
  { id: 'claude-sonnet-5-6', label: 'Sonnet 5.6' },
  { id: 'claude-haiku-5-5', label: 'Haiku 5.5' },
  { id: 'claude-fable-5-2', label: 'Fable 5.2' },
];

function readSettings(): Record<string, any> {
  try {
    return JSON.parse(fs.readFileSync(settingsFile(), 'utf8'));
  } catch {
    return {};
  }
}

export function getModel(): string {
  const saved = readSettings().model;
  if (MODELS.some((m) => m.id === saved)) return saved;
  return process.env.STUDIO_MODEL || MODELS[0].id;
}

export function setModel(model: string) {
  if (!MODELS.some((m) => m.id === model)) throw new Error(`Unknown model: ${model}`);
  fs.mkdirSync(path.dirname(settingsFile()), { recursive: true });
  fs.writeFileSync(settingsFile(), JSON.stringify({ ...readSettings(), model }, null, 2));
}

const LIMIT_RE = /usage limit|rate.?limit|limit reached|429|quota/i;
function limitHint(message: string): string {
  if (!LIMIT_RE.test(message)) return message;
  const label = MODELS.find((m) => m.id === getModel())?.label || getModel();
  return `${label} usage limit reached. Switch to another model or Claude account in the sidebar and send again.\n(${message})`;
}
const IMAGE_EXT = /\.(png|jpe?g|webp|gif)$/i;

const WINDOWS_NOTE =
  process.platform === 'win32'
    ? '\n- This studio computer runs Windows. Run Python as `python` (or `py -3`), not `python3`, even where a skill or script docs say python3. Use forward slashes or quoted Windows paths in Bash; ffmpeg/ffprobe must be on PATH. After Effects is driven by ae_run.py through AfterFX.exe.'
    : '';

const STUDIO_PROMPT = `You are running inside Reel Studio, a browser chat app that video editors use instead of the terminal.
- The editor cannot see tool output or the terminal. Say in plain words what you did and where outputs were written (paths relative to the work folder).
- When a decision is genuinely the editor's, ask with AskUserQuestion; it shows as clickable cards in their chat.
- Keep progress messages short. Put finished videos in exports/ so they appear in the editor's player.
- A "Typography" block comes from the editor's text panel: follow it exactly. Its fonts are installed in ~/Library/Fonts; set them in AE by the PostScript names given.
- API keys live in single-line files, not env vars: ElevenLabs in ~/.elevenlabs_key (header xi-api-key), Magnific in ~/.magnific_key (header x-magnific-api-key; it also runs Mystic images and Kling image-to-video). Read them inside your scripts and never print them. If a file is missing, ask the editor to create it. ~/.r2_key is JSON (account_id, access_key_id, secret_access_key, bucket) for the Cloudflare R2 bucket that gives lip-sync models temporary public links. Higgsfield (~/.higgsfield_key, one line KEY_ID:KEY_SECRET, header "Authorization: Key ID:SECRET") is the FIRST choice for AI video clips (image-to-video: Kling 3.0 std, Seedance 2.0) within the editor's approved USD cap (--higgsfield-cap), and an experimental AI speaker; Magnific Kling is the fallback for video. The OpenArt CLI (~/.local/bin/openart, login kept in ~/.openart/) is only an editor-approved fallback for AI video when Magnific and Higgsfield can't be used. HeyGen (~/.heygen_key, header X-Api-Key) is an opt-in AI speaker (Avatar 6 lip-sync to our own voice), used only with an editor-approved USD cap. Pixabay (~/.pixabay_key, query param key=) is the free stock B-roll fallback when Magnific stock has no good match or no API access: use studio/pipelines/ai_ad/pixabay.py (search / get; it caches searches 24 h and writes a credit sidecar). Download only the clips you pick; most Pixabay clips are 16:9, so prefer portrait hits or crop to 9:16. OpenAI GPT Image (~/.openai_key, connected from the Studio sidebar; billed per image, about $0.06 at medium) makes any still: scenes, faces, product re-shoots from the real product photo as a reference, and text/poster/CTA cards (it renders text well). Use studio/pipelines/ai_ad/openai_image.py (check / quote / gen / edit, 9:16 1080x1920 by default) and only with an editor-approved USD cap (--openai-cap).
- For a product URL -> AI ad / AI video request (including messages that start with "Generate AI Video: make a ... AI product ad"), use the ai-product-ad skill and its scripts. For a topic -> talking AI character reel ("Generate AI Video: make a ... AI character reel", or a request like a devotional/explainer reel where an animated character talks to camera), use the ai-character-reel skill. Never skip their approval gates or caps. For editing a client's raw footage in a job that has a client profile, use the client-edit skill.
- Every wait loop must also exit when the process it waits on is gone, and have a max-time cap; never wait only on log text (aerender can finish without writing "Total Time Elapsed"). Don't test \`pgrep -f name\` inside a loop whose own command contains that name, since it matches itself forever: wait on a saved PID with \`kill -0 $PID\`, or write the pattern as \`[n]ame\`.${WINDOWS_NOTE}`;

// Bash commands that run without asking: the media toolchain used in every edit, plus read-only shell basics.
const SAFE_BASH = new Set([
  'ffmpeg', 'ffprobe', 'python', 'python3', 'py', 'osascript', 'aerender', 'whisper', 'sips', 'ls', 'cat', 'head', 'tail',
  'wc', 'grep', 'find', 'mkdir', 'cp', 'echo', 'cd', 'pwd', 'stat', 'file', 'du', 'sed', 'awk', 'sort', 'uniq',
  'date', 'sleep', 'test', 'true', 'for', 'do', 'done', 'if', 'then', 'fi', 'printf', 'node', 'mdls', 'open',
]);
const SAFE_TOOLS = new Set([
  'Read', 'Glob', 'Grep', 'WebSearch', 'WebFetch', 'Skill', 'ToolSearch', 'TodoWrite', 'EnterPlanMode', 'ExitPlanMode',
  'Monitor', 'ListMcpResourcesTool', 'ReadMcpResourceTool',
]);

// House-style memory: the one Claude Code keeps for this repo. Jobs run in their own work folder, so Claude Code only
// loads that folder's memory; this shares the editing preferences across every job (and every Mac set up from the kit).
const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const HISTORY_SCRIPT = path.join(REPO_ROOT, 'studio/pipelines/client_history.py');
export const SHARED_MEMORY =
  process.env.STUDIO_MEMORY_DIR ||
  path.join(os.homedir(), '.claude/projects', REPO_ROOT.replace(/[^A-Za-z0-9]/g, '-'), 'memory');

/** The shared memory index, read fresh each turn so preferences saved by another job show up. */
function sharedMemoryPrompt(): string {
  let index = '';
  try {
    index = fs.readFileSync(path.join(SHARED_MEMORY, 'MEMORY.md'), 'utf8').trim();
  } catch {
    return '';
  }
  return `

# Shared house-style memory
These are the editor team's standing preferences, shared by every job. The files are in ${SHARED_MEMORY}.
Before planning an edit, read the files below that bear on it, and follow them over your defaults. Instructions in this job's chat override them.
When the editor gives feedback that applies beyond this video (style, effects, music, text, tools to avoid), save it in that folder in the same format and add its line to MEMORY.md there. Update an existing file rather than duplicating it. Feedback only about this job's client goes in that client's memory folder (see the Client section below); facts about this one video only go to this job's own memory.

${index}`;
}

/** The premiere-pro server exactly as the user's Claude Code has it configured (command + env from ~/.claude.json). */
function userMcpServers(): Record<string, McpServerConfig> {
  try {
    const cfg = JSON.parse(fs.readFileSync(path.join(os.homedir(), '.claude.json'), 'utf8'));
    const servers = cfg.mcpServers || {};
    return servers['premiere-pro'] ? { 'premiere-pro': servers['premiere-pro'] } : {};
  } catch {
    return {};
  }
}

function bashIsSafe(cmd: string): boolean {
  // every segment between ; && || | must start with a known command (paths allowed: /x/y/aerender -> aerender)
  return cmd
    .split(/;|&&|\|\||\||\n/)
    .map((s) => s.trim().replace(/^(\w+=\S*\s+)+/, '')) // drop leading VAR=value
    .filter(Boolean)
    .every((s) => {
      const first = s.split(/\s+/)[0].replace(/^["']|["']$/g, '');
      return SAFE_BASH.has(path.basename(first));
    });
}

function summarize(name: string, input: Record<string, any>): string {
  if (name === 'Bash') return input.description || String(input.command).slice(0, 120);
  if (['Read', 'Write', 'Edit'].includes(name)) return `${name} ${path.basename(String(input.file_path))}`;
  if (name.startsWith('mcp__premiere-pro__')) {
    const tool = name.slice('mcp__premiere-pro__'.length);
    return `Premiere: ${tool === 'invoke_tool' ? input.name : tool}`.replace(/_/g, ' ');
  }
  if (name === 'Skill') return `Skill: ${input.skill}`;
  if (name === 'Agent') return `Sub-agent: ${input.description}`;
  return name;
}

function resultText(content: unknown): string {
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) return content.map((c: any) => (c.type === 'text' ? c.text : `[${c.type}]`)).join('\n');
  return '';
}

type Emit = (ev: ChatEvent) => void;

/**
 * The editor's message as a prompt stream that stays open until close(). A string prompt closes the SDK's input after
 * the first result, so when a background command (Whisper, a render) later wakes the session, its permission prompts
 * fail with "Stream closed".
 */
function openInput(text: string) {
  let close!: () => void;
  const closed = new Promise<void>((r) => (close = r));
  async function* stream(): AsyncGenerator<SDKUserMessage> {
    yield { type: 'user', message: { role: 'user', content: text }, parent_tool_use_id: null };
    await closed;
  }
  return { stream: stream(), close };
}

// After background work ends, how long to wait for the session to wake up and report before calling the job done.
const WAKE_GRACE_MS = 60_000;

export class JobRunner {
  private q?: Query;
  private pending = new Map<string, (v: any) => void>();
  private closeInput?: () => void;
  private bgTasks = new Set<string>();
  private turnEnded = false;
  private wakeTimer?: NodeJS.Timeout;

  constructor(
    public meta: JobMeta,
    private broadcast: (jobId: string, ev: ChatEvent | { status: JobStatus } | { filesChanged: true }) => void,
  ) {}

  get running() {
    return !!this.q;
  }

  private emit: Emit = (ev) => {
    appendEvent(this.meta.id, ev);
    this.broadcast(this.meta.id, ev);
  };

  private setStatus(status: JobStatus) {
    this.meta.status = status;
    saveJob(this.meta);
    this.broadcast(this.meta.id, { status });
  }

  answerQuestion(reqId: string, answers: Record<string, string>) {
    const r = this.pending.get(reqId);
    if (!r) return;
    this.pending.delete(reqId);
    this.emit({ kind: 'question_answered', reqId, answers, at: Date.now() });
    r(answers);
  }

  answerPermission(reqId: string, allow: boolean, message?: string) {
    const r = this.pending.get(reqId);
    if (!r) return;
    this.pending.delete(reqId);
    this.emit({ kind: 'permission_done', reqId, allow, at: Date.now() });
    r({ allow, message });
  }

  async stop() {
    for (const [id, r] of this.pending) r(null), this.pending.delete(id);
    await this.q?.interrupt().catch(() => {});
    this.closeInput?.();
  }

  /** Close the input once a turn has ended and no background task can wake the session again. */
  private settle(afterResult: boolean) {
    clearTimeout(this.wakeTimer);
    if (!this.turnEnded || this.bgTasks.size) return;
    if (afterResult) this.closeInput?.();
    else this.wakeTimer = setTimeout(() => this.closeInput?.(), WAKE_GRACE_MS);
  }

  private ask<T>(ev: ChatEvent & { reqId: string }, signal: AbortSignal): Promise<T | null> {
    return new Promise((resolve) => {
      this.pending.set(ev.reqId, resolve);
      signal.addEventListener('abort', () => {
        if (this.pending.delete(ev.reqId)) resolve(null);
      });
      this.setStatus('waiting');
      this.emit(ev);
    }).then((v) => {
      if (this.q) this.setStatus('running');
      return v as T | null;
    });
  }

  private canUseTool: CanUseTool = async (toolName, input, { signal, title }) => {
    if (toolName === 'AskUserQuestion') {
      const reqId = crypto.randomUUID();
      const answers = await this.ask<Record<string, string>>(
        { kind: 'question', reqId, questions: (input.questions as Question[]) || [], at: Date.now() },
        signal,
      );
      if (!answers) return { behavior: 'deny', message: 'The editor dismissed the question.' };
      return { behavior: 'allow', updatedInput: { ...input, answers } };
    }
    if (SAFE_TOOLS.has(toolName) || toolName.startsWith('mcp__premiere-pro__')) {
      return { behavior: 'allow', updatedInput: input };
    }
    const filePath = typeof input.file_path === 'string' ? path.resolve(input.file_path) : '';
    const inside = (dir: string) => !!filePath && filePath !== dir && isInside(filePath, dir);
    if (['Write', 'Edit', 'NotebookEdit'].includes(toolName) && [this.meta.workdir, studioRoot(), SHARED_MEMORY].some(inside)) {
      return { behavior: 'allow', updatedInput: input };
    }
    if (toolName === 'Bash' && bashIsSafe(String(input.command || ''))) {
      return { behavior: 'allow', updatedInput: input };
    }
    const reqId = crypto.randomUUID();
    const detail = toolName === 'Bash' ? String(input.command) : JSON.stringify(input, null, 2).slice(0, 1500);
    const reply = await this.ask<{ allow: boolean; message?: string }>(
      { kind: 'permission', reqId, tool: toolName, title: title || `Claude wants to use ${toolName}`, detail, at: Date.now() },
      signal,
    );
    if (reply?.allow) return { behavior: 'allow', updatedInput: input };
    return { behavior: 'deny', message: reply?.message || 'The editor denied this action.' };
  };

  /** Run one editor message to completion. Resumes the job's session so context carries across turns. */
  async send(text: string) {
    if (this.q) throw new Error('Claude is still working on this job');
    this.emit({ kind: 'user', text, at: Date.now() });
    this.setStatus('running');
    let ok = false;
    const input = openInput(text);
    this.closeInput = input.close;
    this.bgTasks.clear();
    this.turnEnded = false;
    try {
      this.q = query({
        prompt: input.stream,
        options: {
          cwd: this.meta.workdir,
          model: getModel(),
          resume: this.meta.sessionId,
          settingSources: ['user', 'project', 'local'],
          systemPrompt: { type: 'preset', preset: 'claude_code', append: STUDIO_PROMPT + sharedMemoryPrompt() + clientPrompt(this.meta.client, this.meta.reuse, HISTORY_SCRIPT) },
          mcpServers: userMcpServers(),
          permissionMode: 'default',
          canUseTool: this.canUseTool,
        },
      });
      for await (const msg of this.q) ok = this.handle(msg) ?? ok;
    } catch (e: any) {
      const message = e?.message || String(e);
      const signedOut = /not logged in|\/login|401|oauth|authenticat/i.test(message);
      this.emit({ kind: 'error', message: signedOut ? 'Claude is signed out. Use Sign in with Claude in the sidebar, then send again.' : limitHint(message), at: Date.now() });
    } finally {
      clearTimeout(this.wakeTimer);
      input.close();
      this.closeInput = undefined;
      this.q = undefined;
      for (const [id, r] of this.pending) r(null), this.pending.delete(id);
      if (!ok) refreshAccount(); // a failed run may mean the login expired; the sidebar shows it
      this.setStatus(ok ? 'done' : 'error');
      this.broadcast(this.meta.id, { filesChanged: true });
    }
  }

  private handle(msg: SDKMessage): boolean | void {
    if ('session_id' in msg && msg.session_id && msg.session_id !== this.meta.sessionId) {
      this.meta.sessionId = msg.session_id;
      saveJob(this.meta);
    }
    const now = Date.now();
    if (msg.type === 'assistant' && !msg.parent_tool_use_id) {
      this.turnEnded = false; // a background task woke the session: keep the input open for this turn
      clearTimeout(this.wakeTimer);
      for (const b of msg.message.content as any[]) {
        if (b.type === 'text' && b.text.trim()) this.emit({ kind: 'assistant', text: b.text, at: now });
        if (b.type === 'tool_use' && b.name !== 'AskUserQuestion') {
          this.emit({ kind: 'tool', id: b.id, name: b.name, summary: summarize(b.name, b.input || {}), at: now });
          if (b.name === 'Read' && IMAGE_EXT.test(String(b.input?.file_path))) {
            const rel = path.relative(this.meta.workdir, path.resolve(this.meta.workdir, b.input.file_path));
            if (!rel.startsWith('..')) this.emit({ kind: 'image', path: rel, at: now });
          }
        }
      }
    } else if (msg.type === 'user' && !msg.parent_tool_use_id && Array.isArray(msg.message.content)) {
      for (const b of msg.message.content as any[]) {
        if (b.type !== 'tool_result') continue;
        this.emit({ kind: 'tool_done', id: b.tool_use_id, ok: !b.is_error, preview: resultText(b.content).slice(0, 600), at: now });
      }
      this.broadcast(this.meta.id, { filesChanged: true });
    } else if (msg.type === 'result') {
      const text = String((msg as any).result || '');
      const ok = msg.subtype === 'success' && !((msg as any).is_error && LIMIT_RE.test(text));
      if (!ok) this.emit({ kind: 'error', message: limitHint(text || `Run ended: ${msg.subtype}`), at: now });
      this.emit({ kind: 'result', ok, costUsd: msg.total_cost_usd, durationMs: msg.duration_ms, at: now });
      this.turnEnded = true;
      this.settle(true);
      return ok;
    } else if (msg.type === 'system' && msg.subtype === 'background_tasks_changed') {
      this.bgTasks = new Set(msg.tasks.filter((t) => !t.ambient).map((t) => t.task_id));
      this.settle(false);
    }
  }
}
