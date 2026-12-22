// "Generate AI Video": turns the sidebar form into a job plus its first message, which runs the ai-product-ad skill
// (product link) or the ai-character-reel skill (topic -> talking AI character reel).
import { aiAdFolder } from './paths.js';
import type { AiAdRequest } from './protocol.js';

const LANGUAGES = ['Hinglish', 'Hindi', 'English'] as const;
const STYLES: Record<AiAdRequest['style'], string> = {
  mixed: 'mixed: the influencer on camera for the hook and the CTA, VO over product B-roll in the middle',
  influencer: 'mostly the influencer talking on camera',
  voiceover: 'mostly VO over product B-roll, little or no talking head',
};

function slugify(s: string, fallback: string): string {
  return (
    s
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_|_$/g, '')
      .slice(0, 40) || fallback
  );
}

export function checkAiAd(b: any): AiAdRequest {
  const kind: AiAdRequest['kind'] = b?.kind === 'character' ? 'character' : 'product';
  const language = LANGUAGES.includes(b?.language) ? b.language : kind === 'character' ? 'Hindi' : 'Hinglish';
  const style = (b?.style in STYLES ? b.style : 'mixed') as AiAdRequest['style'];
  const cap = Math.max(0, Math.min(5000, Math.round(Number(b?.cap ?? 1000)) || 0));
  const videoExtra = Math.max(0, Math.min(3000, Math.round(Number(b?.videoExtra ?? 300)) || 0));
  const hf = Number(b?.higgsfieldCap ?? 5);
  const higgsfieldCap = Math.max(0, Math.min(50, Number.isFinite(hf) ? Math.round(hf * 100) / 100 : 5));
  const notes = String(b?.notes || '').trim().slice(0, 2000);

  if (kind === 'character') {
    const topic = String(b?.topic || '').trim().slice(0, 2000);
    if (!topic) throw new Error('Enter what the reel is about (topic or script idea)');
    const character = String(b?.character || '').trim().slice(0, 500);
    const duration = [30, 45, 60].includes(Number(b?.duration)) ? Number(b.duration) : 45;
    const slug = slugify(topic.split(/\s+/).slice(0, 6).join(' '), 'character_reel');
    const name = String(b?.name || '').trim() || `AI reel: ${topic.slice(0, 40)}`;
    const workdir = String(b?.workdir || '').trim() || aiAdFolder(slug);
    return { kind, url: '', topic, character, name, workdir, language, style, duration, cap, videoExtra, higgsfieldCap, notes };
  }

  const url = String(b?.url || '').trim();
  let u: URL;
  try {
    u = new URL(url);
  } catch {
    throw new Error('Enter the full product link, starting with https://');
  }
  if (!/^https?:$/.test(u.protocol)) throw new Error('The product link must start with http:// or https://');
  const duration = [15, 30].includes(Number(b?.duration)) ? Number(b.duration) : 30;
  const slug = slugify(
    u.hostname.replace(/^www\./, '').split('.')[0] + '-' + (u.pathname.split('/').filter(Boolean).pop() || 'product'),
    'product',
  );
  const name = String(b?.name || '').trim() || `AI ad: ${slug.replace(/_/g, ' ')}`;
  const workdir = String(b?.workdir || '').trim() || aiAdFolder(slug);
  return { kind, url, topic: '', character: '', name, workdir, language, style, duration, cap, videoExtra, higgsfieldCap, notes };
}

function higgsfieldLine(r: AiAdRequest): string {
  return r.higgsfieldCap > 0
    ? `- AI video clips: Higgsfield first, approved cap $${r.higgsfieldCap.toFixed(2)} (Kling 3.0 ~$0.36 per 5 s clip, Seedance 2.0 ~$0.87). Pass --provider higgsfield --higgsfield-cap ${r.higgsfieldCap} to gen_broll.py. Magnific Kling only if I pick it.`
    : '- AI video clips: no Higgsfield budget; use stills with AE push-ins, or ask me before any paid video.';
}

export function aiAdPrompt(r: AiAdRequest): string {
  const lines =
    r.kind === 'character'
      ? [
          `Generate AI Video: make a ${r.duration} s 9:16 AI character reel about: ${r.topic}`,
          '',
          'Use the ai-character-reel skill and follow its steps and approval gates.',
          r.character ? `- Character: ${r.character}` : '- Character: suggest one that fits the topic, and show it in the script step',
          `- Language: ${r.language}${r.language === 'Hinglish' ? ' (Hindi speech, subtitles in Latin script)' : ''}`,
          `- Length: ${r.duration} s`,
          `- Magnific cap: ${r.cap} credits for stills (+ OmniHuman lip-sync if picked). Pass --cap ${r.cap} --video-extra ${r.videoExtra}.`,
          higgsfieldLine(r),
          r.notes ? `- Editor notes: ${r.notes}` : '',
          '',
          'Start with step 1 (write the script). Show me the script and the cost estimate before any paid call.',
        ]
      : [
          `Generate AI Video: make a ${r.duration} s 9:16 AI product ad for ${r.url}`,
          '',
          'Use the ai-product-ad skill and follow its steps and approval gates.',
          `- Language: ${r.language}${r.language === 'Hinglish' ? ' (Hindi speech, subtitles in Latin script)' : ''}`,
          `- Style: ${STYLES[r.style]}`,
          `- Credit cap: ${r.cap} Magnific credits for stills + lip-sync, plus ${r.videoExtra} more only for Magnific AI video (Kling, fallback); hard total ${r.cap + r.videoExtra}. Pass --cap ${r.cap} --video-extra ${r.videoExtra} to the scripts.`,
          higgsfieldLine(r),
          `- Length: ${r.duration} s${r.duration !== 30 ? ' (scale the beats and word count to this length)' : ''}`,
          r.notes ? `- Editor notes: ${r.notes}` : '',
          '',
          'Start with step 1 (read the product page and write the script). Show me the script and the credit estimate before any paid call.',
        ];
  return lines.filter((l, i, a) => l !== '' || a[i - 1] !== '').join('\n');
}
