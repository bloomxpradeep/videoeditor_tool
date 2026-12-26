// Messages between the Reel Studio server and the browser. Shared by server/ and ui/.

export type JobStatus = 'idle' | 'running' | 'waiting' | 'done' | 'error';

export interface JobMeta {
  id: string;
  name: string;
  workdir: string;
  sessionId?: string;
  /** client profile slug (<Studio folder>/_studio/clients/<slug>); none = house style only */
  client?: string;
  /** reuse these parts of an earlier video of the same client, instead of picking fresh ones */
  reuse?: ReuseRequest;
  status: JobStatus;
  createdAt: number;
  updatedAt: number;
}

// "Generate AI Video" form: a product link -> ai-product-ad skill, or a topic -> ai-character-reel skill.
export interface AiAdRequest {
  kind: 'product' | 'character';
  url: string; // product ads only
  topic: string; // character reels only: what the reel is about / script idea
  character: string; // character reels only: the AI character's look (optional)
  name: string;
  workdir: string;
  language: 'Hinglish' | 'Hindi' | 'English';
  style: 'mixed' | 'influencer' | 'voiceover';
  duration: number; // seconds: 15 or 30 (product), 30 / 45 / 60 (character)
  cap: number; // Magnific credits for stills + lip-sync
  videoExtra: number; // extra Magnific credits only for Magnific AI video (Kling, fallback)
  higgsfieldCap: number; // USD the editor approves for Higgsfield AI video (first choice for video clips)
  notes: string;
  client?: string;
  reuse?: ReuseRequest;
}

// Client profiles: the editor picks one per job, and Claude edits in that client's style.
export type ReusePart = 'broll' | 'effects' | 'captions' | 'music';

export interface ReuseRequest {
  job: string; // the history entry's job name or id
  parts: ReusePart[];
}

export interface ClientInfo {
  slug: string;
  name: string;
  language?: string;
  createdAt: number;
  /** finished videos logged in history.jsonl, newest first (for the "reuse from" picker) */
  videos: { job: string; date: string }[];
}

export interface QuestionOption {
  label: string;
  description: string;
  preview?: string;
}

export interface Question {
  question: string;
  header: string;
  options: QuestionOption[];
  multiSelect: boolean;
}

// One entry in a job's chat log (chat.jsonl). The UI rebuilds the whole conversation from these.
export type ChatEvent =
  | { kind: 'user'; text: string; at: number }
  | { kind: 'assistant'; text: string; at: number }
  | { kind: 'tool'; id: string; name: string; summary: string; at: number }
  | { kind: 'tool_done'; id: string; ok: boolean; preview: string; at: number }
  | { kind: 'image'; path: string; at: number }
  | { kind: 'question'; reqId: string; questions: Question[]; at: number }
  | { kind: 'question_answered'; reqId: string; answers: Record<string, string>; at: number }
  | { kind: 'permission'; reqId: string; tool: string; title: string; detail: string; at: number }
  | { kind: 'permission_done'; reqId: string; allow: boolean; at: number }
  | { kind: 'result'; ok: boolean; costUsd?: number; durationMs?: number; at: number }
  | { kind: 'error'; message: string; at: number };

export interface FileEntry {
  path: string; // relative to the job's workdir
  size: number;
  mtime: number;
  type: 'video' | 'image' | 'other';
}

// Typography panel: the text looks Claude can build, and the fonts installed in ~/Library/Fonts.
export interface TextStyle {
  id: string;
  name: string;
  bestFor: string;
  ref: string; // where the look is already built, passed to Claude with the choice
}

export interface FontFamily {
  family: string;
  files: string[]; // relative to ~/Library/Fonts
  postscript: string[];
}

// The Claude account jobs run under on this Mac; `login` is set while a sign-in is in progress.
export interface ModelOption {
  id: string;
  label: string;
}

export interface ClaudeAccount {
  loggedIn: boolean;
  email?: string;
  plan?: string;
  method?: string;
  checking?: boolean;
  error?: string;
  login?: { url?: string; error?: string };
}

/** The user's Studio folder: new jobs go in <root>/<job>, Studio's data in <root>/_studio. */
export interface StudioFolder {
  root: string;
  /** false until the user picks one (first-run banner) */
  configured: boolean;
  sep: string;
}

export type ServerMsg =
  | { type: 'jobs'; jobs: JobMeta[] }
  | { type: 'claude'; account: ClaudeAccount }
  | { type: 'model'; model: string }
  | { type: 'studioFolder'; folder: StudioFolder }
  | { type: 'history'; jobId: string; events: ChatEvent[] }
  | { type: 'event'; jobId: string; event: ChatEvent }
  | { type: 'status'; jobId: string; status: JobStatus }
  | { type: 'files_changed'; jobId: string };

export type ClientMsg =
  | { type: 'subscribe'; jobId: string }
  | { type: 'send'; jobId: string; text: string }
  | { type: 'answer'; jobId: string; reqId: string; answers: Record<string, string> }
  | { type: 'permission'; jobId: string; reqId: string; allow: boolean; message?: string }
  | { type: 'stop'; jobId: string };
