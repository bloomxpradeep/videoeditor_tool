import { useEffect, useState } from 'react';
import type { ClientInfo, ReusePart, ReuseRequest } from '../../server/protocol';

// Client profiles: the picker in the job forms, and the "New client" form that sets one up.

export interface ClientChoice {
  client?: string;
  reuse?: ReuseRequest;
}

let cache: ClientInfo[] | undefined;
const listeners = new Set<(c: ClientInfo[]) => void>();

export async function reloadClients() {
  const r = await fetch('/api/clients');
  cache = r.ok ? await r.json() : [];
  for (const l of listeners) l(cache!);
}

export function useClients(): ClientInfo[] {
  const [clients, setClients] = useState<ClientInfo[]>(cache || []);
  useEffect(() => {
    listeners.add(setClients);
    if (!cache) reloadClients().catch(() => {});
    return () => void listeners.delete(setClients);
  }, []);
  return clients;
}

const PARTS: { id: ReusePart; label: string }[] = [
  { id: 'broll', label: 'B-roll' },
  { id: 'effects', label: 'Effects' },
  { id: 'captions', label: 'Captions' },
  { id: 'music', label: 'Music' },
];

export function ClientPicker(props: { value: ClientChoice; onChange: (v: ClientChoice) => void }) {
  const clients = useClients();
  const [creating, setCreating] = useState(false);
  const current = clients.find((c) => c.slug === props.value.client);
  const reuse = props.value.reuse;

  function setReuse(job: string, parts: ReusePart[]) {
    props.onChange({ client: props.value.client, reuse: job ? { job, parts } : undefined });
  }

  return (
    <>
      <label>
        Client
        <select
          value={props.value.client || ''}
          onChange={(e) => {
            if (e.target.value === '__new') return setCreating(true);
            props.onChange({ client: e.target.value || undefined });
          }}
        >
          <option value="">No client (house style)</option>
          {clients.map((c) => (
            <option key={c.slug} value={c.slug}>
              {c.name}
            </option>
          ))}
          <option value="__new">+ New client…</option>
        </select>
      </label>
      {current && (
        <small>
          Claude follows {current.name}'s profile and picks B-roll, effects, captions and music that their last videos didn't use.
        </small>
      )}
      {current && current.videos.length > 0 && (
        <label>
          Reuse from an earlier video (optional)
          <select value={reuse?.job || ''} onChange={(e) => setReuse(e.target.value, reuse?.parts.length ? reuse.parts : ['captions'])}>
            <option value="">Nothing, all fresh</option>
            {current.videos.map((v, i) => (
              <option key={i} value={v.job}>
                {v.job} {v.date && `(${v.date})`}
              </option>
            ))}
          </select>
        </label>
      )}
      {current && reuse && (
        <div className="reuse-parts">
          {PARTS.map((p) => (
            <label key={p.id} className="check">
              <input
                type="checkbox"
                checked={reuse.parts.includes(p.id)}
                onChange={(e) =>
                  setReuse(reuse.job, e.target.checked ? [...reuse.parts, p.id] : reuse.parts.filter((x) => x !== p.id))
                }
              />
              {p.label}
            </label>
          ))}
        </div>
      )}
      {creating && (
        <NewClientForm
          onClose={() => setCreating(false)}
          onCreated={(c) => {
            setCreating(false);
            props.onChange({ client: c.slug });
          }}
        />
      )}
    </>
  );
}

const FIELDS: { key: string; label: string; placeholder: string; long?: boolean }[] = [
  { key: 'about', label: 'What they sell / do', placeholder: 'e.g. Gemstone and spiritual products shop, gemsguruji.com', long: true },
  { key: 'tone', label: 'Tone', placeholder: 'devotional / premium / energetic / funny…' },
  { key: 'videoTypes', label: 'Video types and length', placeholder: 'e.g. talking-head reels 30–45 s for IG, product ads 30 s' },
  { key: 'colours', label: 'Brand colours', placeholder: '#B8860B gold, #0B1B3F navy' },
  { key: 'fonts', label: 'Fonts', placeholder: 'Montserrat + Castoro (or upload font files below)' },
  { key: 'cta', label: 'CTA / contact / handle', placeholder: 'Order on gemsguruji.com · @gemsguruji' },
  { key: 'always', label: 'Always', placeholder: 'logo top right, real product only…', long: true },
  { key: 'never', label: 'Never', placeholder: 'no AI faces, no music under speech…', long: true },
  { key: 'music', label: 'Music', placeholder: 'soft spiritual, low under the voice' },
  { key: 'caps', label: 'AI tool budget caps', placeholder: 'e.g. Magnific 1000 cr, Higgsfield $5, or none' },
  { key: 'notes', label: 'Past client feedback / notes', placeholder: 'Paste 2–3 feedback messages they sent', long: true },
];

const UPLOADS: { field: string; label: string; accept: string; multiple?: boolean }[] = [
  { field: 'logo', label: 'Logo (transparent PNG / SVG)', accept: '.png,.svg,.webp' },
  { field: 'fonts', label: 'Font files', accept: '.ttf,.otf', multiple: true },
  { field: 'refs', label: 'Reference reels they liked', accept: 'video/*', multiple: true },
  { field: 'music', label: 'Approved music', accept: 'audio/*', multiple: true },
];

export function NewClientForm(props: { onClose: () => void; onCreated: (c: ClientInfo) => void }) {
  const [vals, setVals] = useState<Record<string, string>>({ language: 'Hinglish' });
  const [files, setFiles] = useState<Record<string, FileList | null>>({});
  const [busy, setBusy] = useState('');
  const [err, setErr] = useState('');
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setVals((v) => ({ ...v, [k]: e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr('');
    try {
      setBusy('Creating…');
      const r = await fetch('/api/clients', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(vals),
      });
      const client = await r.json();
      if (!r.ok) throw new Error(client.error || 'Could not create the client');
      const fd = new FormData();
      for (const u of UPLOADS) for (const f of Array.from(files[u.field] || [])) fd.append(u.field, f);
      if ([...fd.keys()].length) {
        setBusy('Uploading files…');
        const up = await fetch(`/api/clients/${client.slug}/files`, { method: 'POST', body: fd });
        if (!up.ok) throw new Error((await up.json()).error || 'The client was made, but the files did not upload');
      }
      await reloadClients();
      props.onCreated(client);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy('');
    }
  }

  return (
    <div className="modal-back" onClick={props.onClose}>
      <form className="modal newjob client-form" onSubmit={submit} onClick={(e) => e.stopPropagation()}>
        <h3>New client</h3>
        <small>Fill what you know; Claude asks for the rest the first time it matters and writes it into the profile.</small>
        <div className="aiad-row">
          <label>
            Name
            <input value={vals.name || ''} onChange={set('name')} placeholder="Gemsguruji" required autoFocus />
          </label>
          <label>
            Language
            <select value={vals.language} onChange={set('language')}>
              <option>Hinglish</option>
              <option>Hindi</option>
              <option>English</option>
            </select>
          </label>
        </div>
        {FIELDS.map((f) => (
          <label key={f.key}>
            {f.label}
            {f.long ? (
              <textarea rows={2} value={vals[f.key] || ''} onChange={set(f.key)} placeholder={f.placeholder} />
            ) : (
              <input value={vals[f.key] || ''} onChange={set(f.key)} placeholder={f.placeholder} />
            )}
          </label>
        ))}
        {UPLOADS.map((u) => (
          <label key={u.field}>
            {u.label}
            <input type="file" accept={u.accept} multiple={u.multiple} onChange={(e) => setFiles((fs) => ({ ...fs, [u.field]: e.target.files }))} />
          </label>
        ))}
        {err && <div className="err">{err}</div>}
        <div className="aiad-row">
          <button type="button" onClick={props.onClose}>
            Cancel
          </button>
          <button className="primary" type="submit" disabled={!!busy}>
            {busy || 'Create client'}
          </button>
        </div>
      </form>
    </div>
  );
}
