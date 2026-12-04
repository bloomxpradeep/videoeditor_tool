// "Generate AI Video": turns the sidebar form into a job plus its first message, which runs the ai-product-ad skill.
import os from 'node:os';
import path from 'node:path';
import type { AiAdRequest } from './protocol.js';

const LANGUAGES = ['Hinglish', 'Hindi', 'English'] as const;
const STYLES: Record<AiAdRequest['style'], string> = {
  mixed: 'mixed: the influencer on camera for the hook and the CTA, VO over product B-roll in the middle',
  influencer: 'mostly the influencer talking on camera',
  voiceover: 'mostly VO over product B-roll, little or no talking head',
};

export function checkAiAd(b: any): AiAdRequest {
  const url = String(b?.url || '').trim();
  let u: URL;
  try {
    u = new URL(url);
  } catch {
    throw new Error('Enter the full product link, starting with https://');
  }
  if (!/^https?:$/.test(u.protocol)) throw new Error('The product link must start with http:// or https://');
  const language = LANGUAGES.includes(b?.language) ? b.language : 'Hinglish';
  const style = (b?.style in STYLES ? b.style : 'mixed') as AiAdRequest['style'];
  const duration = [15, 30].includes(Number(b?.duration)) ? Number(b.duration) : 30;
  const cap = Math.max(0, Math.min(5000, Math.round(Number(b?.cap ?? 1000)) || 0));
  const videoExtra = Math.max(0, Math.min(3000, Math.round(Number(b?.videoExtra ?? 300)) || 0));
  const slug =
    (u.hostname.replace(/^www\./, '').split('.')[0] + '-' + (u.pathname.split('/').filter(Boolean).pop() || 'product'))
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_|_$/g, '')
      .slice(0, 40) || 'product';
  const name = String(b?.name || '').trim() || `AI ad: ${slug.replace(/_/g, ' ')}`;
  const workdir = String(b?.workdir || '').trim() || path.join(os.homedir(), 'Movies/AI_Ads', slug);
  return { url, name, workdir, language, style, duration, cap, videoExtra, notes: String(b?.notes || '').trim().slice(0, 2000) };
}

export function aiAdPrompt(r: AiAdRequest): string {
  return [
    `Generate AI Video: make a ${r.duration} s 9:16 AI product ad for ${r.url}`,
    '',
    'Use the ai-product-ad skill and follow its steps and approval gates.',
    `- Language: ${r.language}${r.language === 'Hinglish' ? ' (Hindi speech, subtitles in Latin script)' : ''}`,
    `- Style: ${STYLES[r.style]}`,
    `- Credit cap: ${r.cap} Magnific credits for stills + lip-sync, plus ${r.videoExtra} more only for AI video (Kling); hard total ${r.cap + r.videoExtra}. Pass --cap ${r.cap} --video-extra ${r.videoExtra} to the scripts.`,
    `- Length: ${r.duration} s${r.duration !== 30 ? ' (scale the beats and word count to this length)' : ''}`,
    r.notes ? `- Editor notes: ${r.notes}` : '',
    '',
    'Start with step 1 (read the product page and write the script). Show me the script and the credit estimate before any paid call.',
  ]
    .filter((l, i, a) => l !== '' || a[i - 1] !== '')
    .join('\n');
}
