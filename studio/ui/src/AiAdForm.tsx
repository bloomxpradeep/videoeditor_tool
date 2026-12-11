import { useState } from 'react';
import type { AiAdRequest } from '../../server/protocol';

// "Generate AI Video": product link + a few defaults -> a new job that runs the ai-product-ad skill.
export function AiAdForm(props: { onCreate: (req: Partial<AiAdRequest>) => Promise<void>; onDone: () => void }) {
  const [url, setUrl] = useState('');
  const [language, setLanguage] = useState<AiAdRequest['language']>('Hinglish');
  const [style, setStyle] = useState<AiAdRequest['style']>('mixed');
  const [duration, setDuration] = useState(30);
  const [cap, setCap] = useState(1000);
  const [videoExtra, setVideoExtra] = useState(300);
  const [notes, setNotes] = useState('');
  const [name, setName] = useState('');
  const [workdir, setWorkdir] = useState('');
  const [more, setMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr('');
    setBusy(true);
    try {
      await props.onCreate({ url: url.trim(), language, style, duration, cap, videoExtra, notes, name: name.trim(), workdir: workdir.trim() });
      props.onDone();
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="newjob aiad" onSubmit={submit}>
      <label>
        Product link
        <input type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://brand.com/products/..." required autoFocus />
      </label>
      <div className="aiad-row">
        <label>
          Language
          <select value={language} onChange={(e) => setLanguage(e.target.value as AiAdRequest['language'])}>
            <option>Hinglish</option>
            <option>Hindi</option>
            <option>English</option>
          </select>
        </label>
        <label>
          Length
          <select value={duration} onChange={(e) => setDuration(Number(e.target.value))}>
            <option value={30}>30 s</option>
            <option value={15}>15 s</option>
          </select>
        </label>
      </div>
      <label>
        Style
        <select value={style} onChange={(e) => setStyle(e.target.value as AiAdRequest['style'])}>
          <option value="mixed">Influencer + product B-roll</option>
          <option value="influencer">Mostly influencer talking</option>
          <option value="voiceover">Mostly voice-over + B-roll</option>
        </select>
      </label>
      <div className="aiad-row">
        <label>
          Credit cap
          <input type="number" min={0} step={50} value={cap} onChange={(e) => setCap(Number(e.target.value))} />
        </label>
        <label>
          + AI video
          <input type="number" min={0} step={50} value={videoExtra} onChange={(e) => setVideoExtra(Number(e.target.value))} />
        </label>
      </div>
      <small>
        Magnific credits. The cap covers images and lip-sync; "+ AI video" is extra only for Kling clips (~325 each). Claude asks before every
        paid step.
      </small>
      <label>
        Notes (optional)
        <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Offer to push, audience, CTA text…" />
      </label>
      <button type="button" className="linkish" onClick={() => setMore((m) => !m)}>
        {more ? 'Hide job name and folder' : 'Job name and folder…'}
      </button>
      {more && (
        <>
          <label>
            Job name
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="from the link" />
          </label>
          <label>
            Folder
            <input value={workdir} onChange={(e) => setWorkdir(e.target.value)} placeholder="Studio folder › AI_Ads › <product>" />
          </label>
        </>
      )}
      {err && <div className="err">{err}</div>}
      <button className="primary" type="submit" disabled={busy}>
        {busy ? 'Starting…' : 'Generate AI Video'}
      </button>
    </form>
  );
}
