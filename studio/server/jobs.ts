// Job store: <Studio folder>/_studio/jobs/<id>/{meta.json, chat.jsonl}. The edit itself lives in the job's workdir.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import type { ChatEvent, FileEntry, JobMeta } from './protocol.js';
import { defaultJobFolder, isInside, jobsDir, validateFolder } from './paths.js';
const VIDEO = new Set(['.mp4', '.mov', '.m4v', '.webm']);
const IMAGE = new Set(['.png', '.jpg', '.jpeg', '.webp', '.gif']);

/** The job's folders always exist, whatever the Studio folder is now. */
export const JOB_SUBDIRS = ['input', 'work', 'exports'];

const jobDir = (id: string) => path.join(jobsDir(), id);

export function listJobs(): JobMeta[] {
  fs.mkdirSync(jobsDir(), { recursive: true });
  return fs
    .readdirSync(jobsDir())
    .map((id) => getJob(id))
    .filter((j): j is JobMeta => !!j)
    .sort((a, b) => b.updatedAt - a.updatedAt);
}

export function getJob(id: string): JobMeta | undefined {
  if (!/^[a-z0-9-]+$/.test(id)) return undefined;
  try {
    return JSON.parse(fs.readFileSync(path.join(jobDir(id), 'meta.json'), 'utf8'));
  } catch {
    return undefined;
  }
}

export function saveJob(meta: JobMeta) {
  meta.updatedAt = Date.now();
  fs.writeFileSync(path.join(jobDir(meta.id), 'meta.json'), JSON.stringify(meta, null, 2));
}

/** "~/x" means the home folder; anything else must be a full path (any drive, not a system folder).
 *  (A relative path would resolve against the server's cwd, i.e. inside the repo.) */
export const expandWorkdir = (workdir: string) => validateFolder(workdir);

/** No workdir: <Studio folder>/<job name>. Either way input/, work/ and exports/ are made up front. */
export function createJob(name: string, workdir?: string, extra: Pick<JobMeta, 'client' | 'reuse'> = {}): JobMeta {
  const abs = workdir?.trim() ? expandWorkdir(workdir) : defaultJobFolder(name);
  for (const sub of JOB_SUBDIRS) fs.mkdirSync(path.join(abs, sub), { recursive: true });
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 30) || 'job';
  const id = `${slug}-${crypto.randomBytes(3).toString('hex')}`;
  fs.mkdirSync(jobDir(id), { recursive: true });
  const meta: JobMeta = { id, name, workdir: abs, ...extra, status: 'idle', createdAt: Date.now(), updatedAt: Date.now() };
  saveJob(meta);
  return meta;
}

export function appendEvent(id: string, ev: ChatEvent) {
  fs.appendFileSync(path.join(jobDir(id), 'chat.jsonl'), JSON.stringify(ev) + '\n');
}

export function readEvents(id: string): ChatEvent[] {
  try {
    return fs
      .readFileSync(path.join(jobDir(id), 'chat.jsonl'), 'utf8')
      .split('\n')
      .filter(Boolean)
      .map((l) => JSON.parse(l));
  } catch {
    return [];
  }
}

/** Resolve a path the browser asked for; only files inside the job's workdir are served. */
export function resolveInWorkdir(meta: JobMeta, p: string): string | undefined {
  const abs = path.resolve(meta.workdir, p);
  return isInside(abs, meta.workdir) ? abs : undefined;
}

/** Media in the folders editors care about: exports/, input/, images/, the workdir root, and the AI-ad stills/clips
 *  in work/images + work/motion (the editor approves those before anything is animated or assembled). */
export function listFiles(meta: JobMeta): FileEntry[] {
  const out: FileEntry[] = [];
  for (const sub of ['', 'exports', 'input', 'images', 'work/images', 'work/motion']) {
    const dir = path.join(meta.workdir, sub);
    let names: string[] = [];
    try {
      names = fs.readdirSync(dir);
    } catch {
      continue;
    }
    for (const n of names) {
      const ext = path.extname(n).toLowerCase();
      const type = VIDEO.has(ext) ? 'video' : IMAGE.has(ext) ? 'image' : 'other';
      if (type === 'other' || n.startsWith('.')) continue;
      const st = fs.statSync(path.join(dir, n));
      if (st.isFile()) out.push({ path: path.join(sub, n), size: st.size, mtime: st.mtimeMs, type });
    }
  }
  return out.sort((a, b) => b.mtime - a.mtime);
}
