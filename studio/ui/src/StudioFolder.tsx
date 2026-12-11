import { useEffect, useState } from 'react';
import type { StudioFolder } from '../../server/protocol';
import { socket } from './ws';

/** The user's Studio folder (where new jobs and Studio's data go), kept live over the socket. */
export function useStudioFolder() {
  const [folder, setFolder] = useState<StudioFolder | null>(null);
  useEffect(() => {
    fetch('/api/studio-folder')
      .then((r) => r.json())
      .then(setFolder)
      .catch(() => {});
    return socket.on((m) => {
      if (m.type === 'studioFolder') setFolder(m.folder);
    });
  }, []);
  return folder;
}

/** Same rule as the server's defaultJobFolder, for the "will be created in" preview. */
export const jobFolderName = (name: string) =>
  name.trim().replace(/[<>:"/\\|?*\x00-\x1f]+/g, ' ').replace(/\s+/g, '_').replace(/^[._]+|[._]+$/g, '').slice(0, 60) || 'job';

type Listing = { path: string; parent?: string; folders: { name: string; path: string }[] };

/** Click through drives and folders on the studio computer; "Use this folder" returns the open path. */
export function FolderBrowser(props: { start?: string; title: string; onPick: (p: string) => void; onClose: () => void }) {
  const [list, setList] = useState<Listing | null>(null);
  const [typed, setTyped] = useState(props.start || '');
  const [err, setErr] = useState('');
  const open = (p?: string) => {
    setErr('');
    fetch('/api/browse' + (p ? `?path=${encodeURIComponent(p)}` : ''))
      .then(async (r) => {
        const d = await r.json();
        if (!r.ok) throw new Error(d.error || 'Could not open that folder');
        setList(d);
        if (d.path) setTyped(d.path);
      })
      .catch((e) => setErr(e.message));
  };
  useEffect(() => open(props.start), []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="modal-back" onClick={props.onClose}>
      <div className="modal folder-browser" onClick={(e) => e.stopPropagation()}>
        <strong>{props.title}</strong>
        <div className="row">
          <input value={typed} onChange={(e) => setTyped(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && open(typed)} placeholder="Paste a folder path" />
          <button className="ghost small" onClick={() => open(typed)}>
            Go
          </button>
        </div>
        <div className="folder-list">
          {list && list.parent !== undefined && (
            <button className="folder" onClick={() => open(list.parent || undefined)}>
              ⬑ Up
            </button>
          )}
          {list?.folders.map((f) => (
            <button key={f.path} className="folder" onClick={() => open(f.path)}>
              📁 {f.name}
            </button>
          ))}
          {list && !list.folders.length && <p className="muted small pad">No folders here. Use this one, or type a new name at the end of the path.</p>}
        </div>
        {err && <div className="err">{err}</div>}
        <div className="row">
          <button className="primary" disabled={!typed.trim()} onClick={() => props.onPick(typed.trim())}>
            Use this folder
          </button>
          <button className="ghost" onClick={props.onClose}>
            Cancel
          </button>
        </div>
        <small className="muted">A folder that doesn't exist yet is created.</small>
      </div>
    </div>
  );
}

/** Sidebar: the current Studio folder with Change…, plus a first-run banner until the user picks one. */
export function StudioFolderBox({ folder }: { folder: StudioFolder | null }) {
  const [browsing, setBrowsing] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  if (!folder) return null;
  const pick = (root: string) =>
    fetch('/api/studio-folder', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ root }) })
      .then(async (r) => {
        const d = await r.json();
        if (!r.ok) throw new Error(d.error || 'Could not use that folder');
        setBrowsing(false);
        setErr('');
        setMsg(d.copied ? "Studio's data was copied to the new folder. Existing jobs stay where they are." : '');
      })
      .catch((e) => setErr(e.message));

  return (
    <div className={`studio-folder small ${folder.configured ? '' : 'first-run'}`}>
      {!folder.configured && <strong>Choose where Reel Studio keeps your projects</strong>}
      <div>
        📁 Studio folder: <strong>{folder.root}</strong>
      </div>
      <div className="row">
        <button className="ghost small" onClick={() => setBrowsing(true)}>
          {folder.configured ? 'Change…' : 'Choose folder…'}
        </button>
        {!folder.configured && (
          <button className="ghost small" onClick={() => pick(folder.root)}>
            Use this one
          </button>
        )}
      </div>
      {msg && <div className="muted">{msg}</div>}
      {err && <div className="err">{err}</div>}
      {browsing && (
        <FolderBrowser
          title="Studio folder: new jobs and Studio's data go here"
          start={folder.root}
          onPick={pick}
          onClose={() => setBrowsing(false)}
        />
      )}
    </div>
  );
}
