// Where Reel Studio keeps things. Each user picks one "Studio folder" (any drive); Studio's own data lives in
// <folder>/_studio (jobs, settings, text styles) and new jobs get <folder>/<job>/{input,work,exports}.
// The choice is saved in ~/.reel_studio.json, the one file that must stay in the home folder.
// Defaults: Mac ~/Movies (what every install used before), Windows ~/Videos/ReelStudio.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const WIN = process.platform === 'win32';
const POINTER = path.join(os.homedir(), '.reel_studio.json');

/** Mac: ~/Movies. Windows: ~/Videos/ReelStudio on a fresh install, but ~/Movies when an older Studio already keeps its
 *  data in ~/Movies/_studio, so an update never hides existing jobs (picking a new folder then copies them across). */
export function defaultRoot(): string {
  const movies = path.join(os.homedir(), 'Movies');
  if (!WIN || fs.existsSync(path.join(movies, '_studio'))) return movies;
  return path.join(os.homedir(), 'Videos', 'ReelStudio');
}

function readPointer(): string | undefined {
  try {
    const r = JSON.parse(fs.readFileSync(POINTER, 'utf8')).root;
    return typeof r === 'string' && path.isAbsolute(r) ? r : undefined;
  } catch {
    return undefined;
  }
}

export const studioRoot = () => process.env.STUDIO_ROOT || readPointer() || defaultRoot();
/** True once the user has chosen a folder (or STUDIO_ROOT is set): no first-run banner then. */
export const rootConfigured = () => !!process.env.STUDIO_ROOT || !!readPointer();
export const dataDir = () => path.join(studioRoot(), '_studio');
export const jobsDir = () => process.env.STUDIO_JOBS_DIR || path.join(dataDir(), 'jobs');
export const settingsFile = () => path.join(dataDir(), 'settings.json');
export const textStylesDir = () => path.join(dataDir(), 'text_styles');
/** One folder per client: client.json, client.md, brand/, refs/, music/, memory/, history.jsonl */
export const clientsDir = () => path.join(dataDir(), 'clients');

/** Windows paths are case-insensitive: compare them lower-cased there. */
const norm = (p: string, win = WIN) => (win ? p.toLowerCase() : p);
export function isInside(child: string, dir: string, win = WIN): boolean {
  const sep = win ? '\\' : '/';
  const c = norm(child, win);
  const d = norm(dir, win).replace(/[\\/]+$/, '');
  return c === d || c.startsWith(d + sep);
}

const BLOCKED_WIN = ['windows', 'program files', 'program files (x86)', 'programdata', '$recycle.bin', 'system volume information'];
const BLOCKED_MAC = ['/System', '/Library', '/usr', '/bin', '/sbin', '/etc', '/var', '/private', '/Applications', '/cores', '/dev'];

/** "~/x" (or "~\x", "~x") = home folder; otherwise the path must be absolute. Drive roots and system folders are
 *  refused. Any other folder, on any drive, is fine. Returns the resolved absolute path. `win` is for tests. */
export function validateFolder(input: string, win = WIN): string {
  const P = win ? path.win32 : path.posix;
  const home = win && !WIN ? 'C:\\Users\\test' : os.homedir();
  const w = String(input || '').trim().replace(/^["']|["']$/g, '');
  if (!w) throw new Error('Choose a folder');
  const p = w.startsWith('~') ? P.join(home, w.slice(1).replace(/^[/\\]+/, '')) : w;
  if (!P.isAbsolute(p) || (win && !/^[a-zA-Z]:[\\/]|^\\\\/.test(p)))
    throw new Error(win ? 'Use a full folder path, e.g. D:\\ReelStudio' : 'Use a full folder path, e.g. ~/Movies/ReelStudio');
  const abs = P.resolve(p);
  if (abs === P.parse(abs).root) throw new Error(`Pick a folder inside the drive, not the drive itself (e.g. ${win ? 'D:\\ReelStudio' : '~/Movies/ReelStudio'})`);
  if (win) {
    const first = abs.slice(P.parse(abs).root.length).split('\\')[0].toLowerCase();
    if (BLOCKED_WIN.includes(first)) throw new Error(`${abs} is a Windows system folder; pick another one`);
  } else if (BLOCKED_MAC.some((d) => abs === d || abs.startsWith(d + '/')) || /^\/Volumes\/[^/]+$/.test(abs)) {
    throw new Error(`${abs} is a system folder or a whole disk; pick a folder inside it`);
  }
  return abs;
}

function assertWritable(dir: string) {
  fs.mkdirSync(dir, { recursive: true });
  const probe = path.join(dir, `.studio_write_test_${process.pid}`);
  try {
    fs.writeFileSync(probe, 'ok');
    fs.rmSync(probe, { force: true });
  } catch {
    throw new Error(`Studio can't write in ${dir}; pick a folder you have access to`);
  }
}

/** Switch the Studio folder. Studio's data is copied (not moved) if the new folder has none yet; jobs keep their
 *  absolute work folders, so old jobs still open. */
export function setStudioRoot(input: string): { root: string; copied: boolean } {
  if (process.env.STUDIO_ROOT) throw new Error('STUDIO_ROOT is set for this server, so the folder is fixed');
  const root = validateFolder(input);
  assertWritable(root);
  const oldData = dataDir();
  const newData = path.join(root, '_studio');
  let copied = false;
  if (!isInside(newData, oldData) && !isInside(oldData, newData) && fs.existsSync(oldData) && !fs.existsSync(newData)) {
    fs.cpSync(oldData, newData, { recursive: true });
    copied = true;
  }
  fs.writeFileSync(POINTER, JSON.stringify({ root }, null, 2));
  fs.mkdirSync(path.join(newData, 'jobs'), { recursive: true });
  return { root, copied };
}

const slugify = (s: string) =>
  s.trim().replace(/[<>:"/\\|?*\x00-\x1f]+/g, ' ').replace(/\s+/g, '_').replace(/^[._]+|[._]+$/g, '').slice(0, 60) || 'job';

/** <root>/<job name>, or <name>_2, _3… if that folder already has files in it. */
export function defaultJobFolder(name: string, base = studioRoot()): string {
  const slug = slugify(name);
  for (let i = 1; ; i++) {
    const p = path.join(base, i === 1 ? slug : `${slug}_${i}`);
    if (!fs.existsSync(p) || fs.readdirSync(p).length === 0) return p;
  }
}

export const aiAdFolder = (slug: string) => defaultJobFolder(slug, path.join(studioRoot(), 'AI_Ads'));

/** Folder browser: subfolders of `dir`; with no dir, the drives (Windows) or home + disks (Mac). */
export function browse(dir?: string): { path: string; parent?: string; folders: { name: string; path: string }[] } {
  if (!dir) {
    if (WIN) {
      const drives = 'CDEFGHIJKLMNOPQRSTUVWXYZ'.split('').map((l) => `${l}:\\`).filter((d) => fs.existsSync(d));
      return { path: '', folders: [{ name: 'Home', path: os.homedir() }, ...drives.map((d) => ({ name: d, path: d }))] };
    }
    let vols: string[] = [];
    try {
      vols = fs.readdirSync('/Volumes').map((v) => path.join('/Volumes', v));
    } catch {}
    return { path: '', folders: [{ name: 'Home', path: os.homedir() }, ...vols.map((v) => ({ name: path.basename(v), path: v }))] };
  }
  const abs = path.resolve(dir);
  const folders = fs
    .readdirSync(abs, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith('.') && !d.name.startsWith('$'))
    .map((d) => ({ name: d.name, path: path.join(abs, d.name) }))
    .sort((a, b) => a.name.localeCompare(b.name));
  const parent = path.dirname(abs);
  return { path: abs, parent: parent === abs ? '' : parent, folders };
}
