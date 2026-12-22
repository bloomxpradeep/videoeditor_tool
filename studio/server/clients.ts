// Client profiles: <Studio folder>/_studio/clients/<slug>/
//   client.json   name, language, colours… (for the UI)
//   client.md     the client's style rules, read by Claude on every turn of that client's jobs
//   brand/ refs/ music/   logo, fonts, reference reels, approved tracks
//   memory/       feedback learned for this client only (same format as the house memory)
//   history.jsonl one line per finished video: the B-roll, effects, captions and music it used (no repeats)
import fs from 'node:fs';
import path from 'node:path';
import type { ClientInfo, ReusePart, ReuseRequest } from './protocol.js';
import { clientsDir } from './paths.js';

export const CLIENT_SUBDIRS = ['brand', 'refs', 'music', 'memory'];
const REUSE_PARTS: ReusePart[] = ['broll', 'effects', 'captions', 'music'];

export const clientSlug = (name: string) =>
  name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_|_$/g, '')
    .slice(0, 40);

const validSlug = (slug: string) => /^[a-z0-9_]+$/.test(slug);

export function clientDir(slug: string): string | undefined {
  if (!validSlug(slug)) return undefined;
  const dir = path.join(clientsDir(), slug);
  return fs.existsSync(path.join(dir, 'client.md')) ? dir : undefined;
}

export interface HistoryEntry {
  job: string;
  jobName?: string;
  date: string;
  [k: string]: unknown;
}

export function readHistory(slug: string): HistoryEntry[] {
  const dir = clientDir(slug);
  if (!dir) return [];
  try {
    return fs
      .readFileSync(path.join(dir, 'history.jsonl'), 'utf8')
      .split('\n')
      .filter(Boolean)
      .flatMap((l) => {
        try {
          return [JSON.parse(l)];
        } catch {
          return [];
        }
      })
      .reverse();
  } catch {
    return [];
  }
}

export function getClient(slug: string): ClientInfo | undefined {
  const dir = clientDir(slug);
  if (!dir) return undefined;
  let meta: any = {};
  try {
    meta = JSON.parse(fs.readFileSync(path.join(dir, 'client.json'), 'utf8'));
  } catch {}
  const videos = readHistory(slug).map((h) => ({ job: String(h.jobName || h.job), date: String(h.date || '') }));
  return {
    slug,
    name: String(meta.name || slug),
    language: meta.language,
    createdAt: Number(meta.createdAt || fs.statSync(dir).ctimeMs),
    videos,
  };
}

export function listClients(): ClientInfo[] {
  fs.mkdirSync(clientsDir(), { recursive: true });
  return fs
    .readdirSync(clientsDir())
    .map((s) => getClient(s))
    .filter((c): c is ClientInfo => !!c)
    .sort((a, b) => a.name.localeCompare(b.name));
}

export interface NewClient {
  name: string;
  about: string;
  language: string;
  tone: string;
  videoTypes: string;
  colours: string;
  fonts: string;
  cta: string;
  always: string;
  never: string;
  music: string;
  caps: string;
  notes: string;
}

const clip = (v: unknown, n = 2000) => String(v ?? '').trim().slice(0, n);
const orTodo = (v: string) => v || '_(not set yet: ask the editor the first time it matters)_';

export function checkNewClient(b: any): NewClient {
  const name = clip(b?.name, 80);
  if (!clientSlug(name)) throw new Error('Give the client a name');
  const c: NewClient = {
    name,
    about: clip(b?.about),
    language: clip(b?.language, 40) || 'Hinglish',
    tone: clip(b?.tone, 300),
    videoTypes: clip(b?.videoTypes, 500),
    colours: clip(b?.colours, 300),
    fonts: clip(b?.fonts, 300),
    cta: clip(b?.cta, 500),
    always: clip(b?.always),
    never: clip(b?.never),
    music: clip(b?.music, 500),
    caps: clip(b?.caps, 300),
    notes: clip(b?.notes, 4000),
  };
  return c;
}

function clientMd(c: NewClient): string {
  return `# ${c.name}

Client profile for Reel Studio. Claude reads this on every turn of this client's jobs.
Edit it freely: the editor's chat beats it, it beats the house style.

## Brand
${orTodo(c.about)}

- Logo: brand/ (use the transparent PNG; placement below)
- Colours: ${orTodo(c.colours)}
- Fonts: ${orTodo(c.fonts)}

## Audience, language and tone
- Language: ${c.language}
- Tone: ${orTodo(c.tone)}

## Video types they order
${orTodo(c.videoTypes)}

## Fixed elements (same in every video)
- CTA / contact / handle: ${orTodo(c.cta)}
- Logo placement: _(not set yet)_
- Intro / outro / end card: _(not set yet)_

## Text and captions
- Allowed text styles: _(not set yet: pick from the studio text styles that fit the brand)_
- Caption look: _(not set yet)_

## Music
${orTodo(c.music)}

## Always
${orTodo(c.always)}

## Never
${orTodo(c.never)}

## AI tool budget caps
${orTodo(c.caps)}

## Reference reels
Put 2–5 approved reels in refs/ with one line each here on what to copy.

## Notes
${c.notes || '-'}
`;
}

export function createClient(c: NewClient): ClientInfo {
  const slug = clientSlug(c.name);
  const dir = path.join(clientsDir(), slug);
  if (fs.existsSync(path.join(dir, 'client.md'))) throw new Error(`A client called "${c.name}" already exists`);
  for (const sub of CLIENT_SUBDIRS) fs.mkdirSync(path.join(dir, sub), { recursive: true });
  fs.writeFileSync(
    path.join(dir, 'client.json'),
    JSON.stringify({ name: c.name, language: c.language, colours: c.colours, fonts: c.fonts, createdAt: Date.now() }, null, 2),
  );
  fs.writeFileSync(path.join(dir, 'client.md'), clientMd(c));
  fs.writeFileSync(path.join(dir, 'memory', 'MEMORY.md'), '');
  return getClient(slug)!;
}

/** Uploaded files go to the client's brand/, refs/ or music/ folder, by the form field they came in. */
export function clientUploadDir(slug: string, field: string): string | undefined {
  const dir = clientDir(slug);
  const sub = { logo: 'brand', fonts: 'brand', brand: 'brand', refs: 'refs', music: 'music' }[field];
  return dir && sub ? path.join(dir, sub) : undefined;
}

export function checkClientChoice(b: any): { client?: string; reuse?: ReuseRequest } {
  const client = clip(b?.client, 40);
  if (!client) return {};
  if (!clientDir(client)) throw new Error(`Unknown client: ${client}`);
  const job = clip(b?.reuse?.job, 200);
  const parts = Array.isArray(b?.reuse?.parts) ? b.reuse.parts.filter((p: any) => REUSE_PARTS.includes(p)) : [];
  return job && parts.length ? { client, reuse: { job, parts } } : { client };
}

function listDir(dir: string): string[] {
  try {
    return fs.readdirSync(dir).filter((f) => !f.startsWith('.'));
  } catch {
    return [];
  }
}

const PART_LABEL: Record<ReusePart, string> = {
  broll: 'B-roll clips',
  effects: 'effects / transitions / grade',
  captions: 'caption and text style',
  music: 'music and SFX',
};

/** The system-prompt block for a client job: the profile, its memory and the no-repeat rule. Read fresh each turn. */
export function clientPrompt(slug: string | undefined, reuse: ReuseRequest | undefined, historyScript: string): string {
  if (!slug) {
    return `

# Client
This job has no client profile, so the house style applies. If the editor names a client that has a profile in ${clientsDir()}, say so and use it.`;
  }
  const dir = clientDir(slug);
  if (!dir) return `\n\n# Client\nThis job's client profile "${slug}" is missing from ${clientsDir()}. Tell the editor, and use the house style.`;
  const read = (f: string, n = 24000) => {
    try {
      return fs.readFileSync(path.join(dir, f), 'utf8').trim().slice(0, n);
    } catch {
      return '';
    }
  };
  const memIndex = read('memory/MEMORY.md', 8000);
  const files = ['brand', 'refs', 'music']
    .map((d) => `- ${d}/: ${listDir(path.join(dir, d)).join(', ') || '(empty)'}`)
    .join('\n');
  const reuseLine = reuse
    ? `\n**The editor asked to REUSE from "${reuse.job}": ${reuse.parts.map((p) => PART_LABEL[p]).join(', ')}.** Find that entry with \`python3 "${historyScript}" show "${dir}" "${reuse.job}"\`, use exactly those items again, and pick everything else fresh. Log them with "reused_from".`
    : '';
  return `

# Client: ${getClient(slug)?.name || slug}
This job is for a client with a profile in ${dir}. Use the client-edit skill for edits of their raw footage. For AI ads or character reels, keep using those skills with this profile on top.
Precedence: this job's chat > this client's profile and memory > the house memory > your defaults.

## client.md
${read('client.md') || '(empty: ask the editor for the basics before the first edit)'}

## Client files
${files}

## Client memory (${path.join(dir, 'memory')})
${memIndex || '(nothing saved yet)'}
Feedback that is only about this client (their brand, their likes, their don'ts) goes in that folder, in the house-memory format, with its line in its MEMORY.md. Style feedback that applies to every client goes in the house memory.

## No repeats
Each video of this client gets fresh B-roll, effects, transitions, caption style and music. Their brand (logo, colours, fonts, CTA) stays the same.
- Before picking any of them, run \`python3 "${historyScript}" used "${dir}" --last 10\` and choose nothing it lists (no same stock clip IDs or files, other search terms, another transition and zoom pattern, a caption style not used in the last 3 videos).
- Keep \`work/edit_manifest.json\` up to date as you pick them (format: \`python3 "${historyScript}" --help\`).
- After the final export, run \`python3 "${historyScript}" log "${dir}" "<work folder>" --job "<job name>"\`.
- Reuse something only when the editor asks ("same captions as last video").${reuseLine}`;
}
