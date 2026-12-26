import { useState } from 'react';
import type { AiAdRequest } from '../../server/protocol';
import { ClientPicker, type ClientChoice } from './Clients';

// "Generate AI Video": a product link (product ad) or a topic (talking AI character reel) + a few defaults
// -> a new job that runs the ai-product-ad or ai-character-reel skill.
export function AiAdForm(props: { onCreate: (req: Partial<AiAdRequest>) => Promise<void>; onDone: () => void }) {
  const [kind, setKind] = useState<AiAdRequest['kind']>('product');
  const [url, setUrl] = useState('');
  const [topic, setTopic] = useState('');
  const [character, setCharacter] = useState('');
  const [language, setLanguage] = useState<AiAdRequest['language']>('Hinglish');
  const [style, setStyle] = useState<AiAdRequest['style']>('mixed');
  const [duration, setDuration] = useState(30);
  const [cap, setCap] = useState(1000);
  const [videoExtra, setVideoExtra] = useState(300);
  const [higgsfieldCap, setHiggsfieldCap] = useState(5);
  const [notes, setNotes] = useState('');
  const [name, setName] = useState('');
  const [workdir, setWorkdir] = useState('');
  const [more, setMore] = useState(false);
  const [choice, setChoice] = useState<ClientChoice>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const isChar = kind === 'character';

  function pickKind(k: AiAdRequest['kind']) {
    setKind(k);
    if (k === 'character') {
      setDuration(45);
      setLanguage('Hindi');
      setVideoExtra(0);
    } else {
      setDuration(30);
      setLanguage('Hinglish');
      setVideoExtra(300);
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr('');
    setBusy(true);
    try {
      await props.onCreate({
        kind,
        url: url.trim(),
        topic: topic.trim(),
        character: character.trim(),
        language,
        style,
        duration,
        cap,
        videoExtra,
        higgsfieldCap,
        notes,
        name: name.trim(),
        workdir: workdir.trim(),
        ...choice,
      });
      props.onDone();
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="newjob aiad" onSubmit={submit}>
      <ClientPicker value={choice} onChange={setChoice} />
      <label>
        Type
        <select value={kind} onChange={(e) => pickKind(e.target.value as AiAdRequest['kind'])}>
          <option value="product">Product ad (from a product link)</option>
          <option value="character">Character reel (AI character talks to camera)</option>
        </select>
      </label>
      {isChar ? (
        <>
          <label>
            What is the reel about?
            <textarea
              rows={3}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. 4 things to know before bringing Ganpati Bappa home, told by Bappa himself"
              required
              autoFocus
            />
          </label>
          <label>
            Character (optional)
            <input
              value={character}
              onChange={(e) => setCharacter(e.target.value)}
              placeholder="e.g. cute Pixar-style 3D baby Ganesha, gold crown, red dupatta"
            />
          </label>
        </>
      ) : (
        <label>
          Product link
          <input type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://brand.com/products/..." required autoFocus />
        </label>
      )}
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
            {isChar ? (
              <>
                <option value={30}>30 s</option>
                <option value={45}>45 s</option>
                <option value={60}>60 s</option>
              </>
            ) : (
              <>
                <option value={30}>30 s</option>
                <option value={15}>15 s</option>
              </>
            )}
          </select>
        </label>
      </div>
      {!isChar && (
        <label>
          Style
          <select value={style} onChange={(e) => setStyle(e.target.value as AiAdRequest['style'])}>
            <option value="mixed">Influencer + product B-roll</option>
            <option value="influencer">Mostly influencer talking</option>
            <option value="voiceover">Mostly voice-over + B-roll</option>
          </select>
        </label>
      )}
      <div className="aiad-row">
        <label>
          Credit cap
          <input type="number" min={0} step={50} value={cap} onChange={(e) => setCap(Number(e.target.value))} />
        </label>
        <label>
          Higgsfield $
          <input type="number" min={0} max={50} step={0.5} value={higgsfieldCap} onChange={(e) => setHiggsfieldCap(Number(e.target.value))} />
        </label>
      </div>
      <small>
        Credit cap = Magnific credits for images and lip-sync. Higgsfield $ = API dollars for AI video clips (first choice): Kling 3.0 ~$0.36,
        Seedance 2.0 ~$0.87 per 5 s clip. Claude asks before every paid step.
      </small>
      {more && (
        <label>
          + Magnific video (fallback)
          <input type="number" min={0} step={50} value={videoExtra} onChange={(e) => setVideoExtra(Number(e.target.value))} />
        </label>
      )}
      <label>
        Notes (optional)
        <textarea
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder={isChar ? 'Mood, CTA line, style reference…' : 'Offer to push, audience, CTA text…'}
        />
      </label>
      <button type="button" className="linkish" onClick={() => setMore((m) => !m)}>
        {more ? 'Hide more options' : 'Job name, folder, Magnific video…'}
      </button>
      {more && (
        <>
          <label>
            Job name
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder={isChar ? 'from the topic' : 'from the link'} />
          </label>
          <label>
            Folder
            <input value={workdir} onChange={(e) => setWorkdir(e.target.value)} placeholder="Studio folder › AI_Ads › <name>" />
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
