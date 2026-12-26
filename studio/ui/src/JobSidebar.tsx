import { useState } from 'react';
import type { AiAdRequest, ClaudeAccount, JobMeta, JobStatus } from '../../server/protocol';
import { AiAdForm } from './AiAdForm';
import { ClientPicker, useClients, type ClientChoice } from './Clients';
import { ClaudeAccountBox } from './ClaudeAccount';
import { FolderBrowser, StudioFolderBox, jobFolderName, useStudioFolder } from './StudioFolder';

const LABEL: Record<JobStatus, string> = {
  idle: 'New',
  running: 'Working',
  waiting: 'Needs you',
  done: 'Done',
  error: 'Stopped',
};

export function JobSidebar(props: {
  jobs: JobMeta[];
  current: string;
  account: ClaudeAccount;
  onPick: (id: string) => void;
  onCreate: (name: string, workdir: string, choice: ClientChoice) => Promise<void>;
  onCreateAiAd: (req: Partial<AiAdRequest>) => Promise<void>;
}) {
  const [adding, setAdding] = useState(false);
  const [aiAd, setAiAd] = useState(false);
  const [name, setName] = useState('');
  const [workdir, setWorkdir] = useState(''); // '' = <Studio folder>/<job name>
  const [browsing, setBrowsing] = useState(false);
  const [choice, setChoice] = useState<ClientChoice>({});
  const clients = useClients();
  const clientName = (slug?: string) => clients.find((c) => c.slug === slug)?.name || slug;
  const [err, setErr] = useState('');
  const folder = useStudioFolder();
  const root = folder?.root || '';
  const sep = folder?.sep || '/';
  const shortDir = (d: string) => (root && d.toLowerCase().startsWith(root.toLowerCase() + sep.toLowerCase()) ? '…' + sep + d.slice(root.length + 1) : d);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr('');
    try {
      await props.onCreate(name.trim(), workdir.trim(), choice);
      setAdding(false);
      setName('');
      setWorkdir('');
      setChoice({});
    } catch (e: any) {
      setErr(e.message);
    }
  }

  return (
    <aside className="sidebar">
      <div className="brand">Reel Studio</div>
      <button
        className="primary wide"
        onClick={() => {
          setAdding((a) => !a);
          setAiAd(false);
        }}
      >
        {adding ? 'Cancel' : '+ New job'}
      </button>
      <button
        className="wide aiad-btn"
        onClick={() => {
          setAiAd((a) => !a);
          setAdding(false);
        }}
      >
        {aiAd ? 'Cancel' : 'Generate AI Video'}
      </button>
      {aiAd && <AiAdForm onCreate={props.onCreateAiAd} onDone={() => setAiAd(false)} />}
      {adding && (
        <form className="newjob" onSubmit={submit}>
          <label>
            Name
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Potli Diwali reel" required autoFocus />
          </label>
          <ClientPicker value={choice} onChange={setChoice} />
          <small>
            Folder: <strong>{workdir || (root ? root + sep + jobFolderName(name || 'job name') : '…')}</strong>
            <br />
            Studio makes input, work and exports inside it; drop your footage into the chat.{' '}
            <button type="button" className="linkish" onClick={() => setBrowsing(true)}>
              {workdir ? 'Change folder…' : 'Use a different folder…'}
            </button>
            {workdir && (
              <>
                {' · '}
                <button type="button" className="linkish" onClick={() => setWorkdir('')}>
                  Back to the Studio folder
                </button>
              </>
            )}
          </small>
          {browsing && (
            <FolderBrowser
              title="Folder for this job (an existing edit folder continues that project)"
              start={workdir || root}
              onPick={(p) => (setWorkdir(p), setBrowsing(false))}
              onClose={() => setBrowsing(false)}
            />
          )}
          {err && <div className="err">{err}</div>}
          <button className="primary" type="submit">
            Create
          </button>
        </form>
      )}
      <nav>
        {props.jobs.map((j) => (
          <button key={j.id} className={`job ${j.id === props.current ? 'active' : ''}`} onClick={() => props.onPick(j.id)}>
            <span className="job-name">{j.name}</span>
            <span className={`pill ${j.status}`}>{LABEL[j.status]}</span>
            {j.client && <span className="job-client">{clientName(j.client)}</span>}
            <span className="job-dir" title={j.workdir}>{shortDir(j.workdir)}</span>
          </button>
        ))}
        {!props.jobs.length && !adding && !aiAd && <p className="muted pad">No jobs yet.</p>}
      </nav>
      <StudioFolderBox folder={folder} />
      <ClaudeAccountBox account={props.account} />
    </aside>
  );
}
