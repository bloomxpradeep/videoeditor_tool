import { useEffect, useState } from 'react';
import type { ClaudeAccount, ModelOption } from '../../server/protocol';
import { socket } from './ws';

const post = (url: string, body?: object) =>
  fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body || {}) }).then(async (r) => {
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || 'Something went wrong');
  });

// Which model jobs run on. Switch when one model's usage runs out; applies from the next message.
function ModelPicker() {
  const [models, setModels] = useState<ModelOption[]>([]);
  const [model, setModel] = useState('');
  const [err, setErr] = useState('');
  useEffect(() => {
    fetch('/api/model')
      .then((r) => r.json())
      .then((d) => (setModels(d.models), setModel(d.model)))
      .catch(() => {});
    return socket.on((m) => {
      if (m.type === 'model') setModel(m.model);
    });
  }, []);
  if (!models.length) return null;
  return (
    <label className="small model-picker">
      Model{' '}
      <select
        value={model}
        onChange={(e) => {
          const next = e.target.value;
          setErr('');
          post('/api/model', { model: next })
            .then(() => setModel(next))
            .catch((x) => setErr(x.message));
        }}
      >
        {models.map((m) => (
          <option key={m.id} value={m.id}>
            {m.label}
          </option>
        ))}
      </select>
      <span className="muted"> · applies to the next message</span>
      {err && <div className="err">{err}</div>}
    </label>
  );
}

// OpenAI API key for GPT Image generation. The key is checked and saved on the studio Mac; it never comes back here.
function OpenAIBox() {
  const [st, setSt] = useState<{ connected: boolean; hint?: string } | null>(null);
  const [key, setKey] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const load = () =>
    fetch('/api/openai')
      .then((r) => r.json())
      .then(setSt)
      .catch(() => {});
  useEffect(() => {
    load();
  }, []);
  const act = (p: Promise<unknown>) => {
    setErr('');
    setBusy(true);
    p.then(load)
      .catch((e) => setErr(e.message))
      .finally(() => setBusy(false));
  };
  if (!st) return null;
  return (
    <div className="small openai-box">
      {st.connected ? (
        <>
          <span className="ok-dot" /> OpenAI images: <strong>connected</strong>
          {st.hint && <span className="muted"> · key {st.hint}</span>}{' '}
          <button className="ghost small" disabled={busy} onClick={() => confirm('Remove the OpenAI key from this Mac?') && act(post('/api/openai/remove'))}>
            Remove
          </button>
        </>
      ) : (
        <form
          className="newjob"
          onSubmit={(e) => {
            e.preventDefault();
            act(post('/api/openai/key', { key }).then(() => setKey('')));
          }}
        >
          <small>OpenAI images (GPT Image): paste an API key from platform.openai.com/api-keys. Billed per image.</small>
          <input type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder="sk-…" autoComplete="off" />
          <button className="primary" type="submit" disabled={busy || !key.trim()}>
            {busy ? 'Checking…' : 'Connect OpenAI'}
          </button>
        </form>
      )}
      {err && <div className="err">{err}</div>}
    </div>
  );
}

// Sidebar footer: which Claude account jobs run under on this Mac, with sign in / switch account / sign out.
export function ClaudeAccountBox({ account }: { account: ClaudeAccount }) {
  const [code, setCode] = useState('');
  const [err, setErr] = useState('');
  const run = (p: Promise<unknown>) => {
    setErr('');
    p.catch((e) => setErr(e.message));
  };

  if (account.checking) return <div className="account muted small">Checking Claude account…</div>;

  if (account.login)
    return (
      <div className="account signing">
        <strong>{account.loggedIn ? 'Switch Claude account' : 'Sign in with Claude'}</strong>
        {account.loggedIn && (
          <p className="small">
            Now: {account.email || 'signed in'}. To use a different account, first switch or log out on claude.ai in this browser.
          </p>
        )}
        {account.login.error ? (
          <div className="err">{account.login.error}</div>
        ) : account.login.url ? (
          <p className="small">A claude.ai tab should have opened. Sign in there with your Claude account; this updates by itself.</p>
        ) : (
          <p className="small muted">Starting sign-in…</p>
        )}
        {account.login.url && (
          <a className="small" href={account.login.url} target="_blank" rel="noreferrer">
            Tab didn’t open? Open the sign-in page
          </a>
        )}
        <form
          className="newjob"
          onSubmit={(e) => {
            e.preventDefault();
            run(post('/api/claude/code', { code }));
            setCode('');
          }}
        >
          <small>If claude.ai shows a code instead, paste it here:</small>
          <input value={code} onChange={(e) => setCode(e.target.value)} placeholder="Paste code" />
          <div className="row">
            <button className="primary" type="submit" disabled={!code.trim()}>
              Submit code
            </button>
            <button className="ghost" type="button" onClick={() => run(post('/api/claude/cancel'))}>
              Cancel
            </button>
          </div>
        </form>
        {err && <div className="err">{err}</div>}
      </div>
    );

  return (
    <div className="account">
      {account.loggedIn ? (
        <>
          <div className="small">
            <span className="ok-dot" /> Claude: <strong>{account.email || 'signed in'}</strong>
            {account.plan && <span className="muted"> · {account.plan}</span>}
          </div>
          <ModelPicker />
          <OpenAIBox />
          <div className="row">
            <button className="ghost small" onClick={() => run(post('/api/claude/login'))}>
              Switch account
            </button>
            <button
              className="ghost small"
              onClick={() => confirm("Sign out of Claude on this computer? Jobs won't run until you sign in again.") && run(post('/api/claude/logout'))}
            >
              Sign out
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="small">{account.error || 'Claude is not signed in. Jobs need a Claude account.'}</div>
          <button className="primary wide" onClick={() => run(post('/api/claude/login'))}>
            Sign in with Claude
          </button>
        </>
      )}
      {err && <div className="err">{err}</div>}
    </div>
  );
}
