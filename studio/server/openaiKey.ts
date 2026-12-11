// OpenAI account for GPT Image: the editor pastes an API key once; it is checked with a free call and saved to
// ~/.openai_key (chmod 600), where studio/pipelines/ai_ad/openai_image.py reads it. The key never goes back to a browser.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const KEY_FILE = path.join(os.homedir(), '.openai_key');

export function openaiStatus(): { connected: boolean; hint?: string } {
  try {
    const k = fs.readFileSync(KEY_FILE, 'utf8').trim();
    return k ? { connected: true, hint: `…${k.slice(-4)}` } : { connected: false };
  } catch {
    return { connected: false };
  }
}

export async function saveOpenaiKey(raw: string): Promise<{ connected: boolean; hint?: string }> {
  const key = raw.trim();
  if (!/^sk-[A-Za-z0-9_\-]{20,}$/.test(key)) throw new Error('That does not look like an OpenAI API key (it starts with sk-)');
  let r: Response;
  try {
    r = await fetch('https://api.openai.com/v1/models', { headers: { Authorization: `Bearer ${key}` }, signal: AbortSignal.timeout(20000) });
  } catch {
    throw new Error('Could not reach OpenAI to check the key; check the internet connection');
  }
  if (r.status === 401) throw new Error('OpenAI rejected this key. Make a new one at platform.openai.com/api-keys');
  if (!r.ok) throw new Error(`OpenAI answered ${r.status} while checking the key`);
  fs.writeFileSync(KEY_FILE, key + '\n', { mode: 0o600 });
  fs.chmodSync(KEY_FILE, 0o600);
  return openaiStatus();
}

export function removeOpenaiKey() {
  fs.rmSync(KEY_FILE, { force: true });
  return openaiStatus();
}
