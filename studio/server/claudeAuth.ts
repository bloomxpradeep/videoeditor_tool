// Claude account for this computer, driven through the claude binary the Agent SDK ships with. The login lands where
// every job's query() already reads it (macOS keychain, or ~/.claude/.credentials.json on Windows/Linux), so signing
// in here is all a new machine needs.
import { spawn, execFile, type ChildProcess } from 'node:child_process';
import { createRequire } from 'node:module';
import type { ClaudeAccount } from './protocol.js';

const require = createRequire(import.meta.url);
const WIN = process.platform === 'win32';

/** The SDK's bundled binary for this OS and CPU, else a claude on PATH (`shell` lets Windows run claude.cmd). */
function claudeBin(): { cmd: string; shell: boolean } {
  const pkg = `@anthropic-ai/claude-agent-sdk-${process.platform}-${process.arch}`;
  for (const name of WIN ? ['claude.exe', 'claude'] : ['claude']) {
    try {
      return { cmd: require.resolve(`${pkg}/${name}`), shell: false };
    } catch {}
  }
  return { cmd: 'claude', shell: WIN };
}

/** Run claude with args; on the shell fallback the args are fixed words, so nothing needs quoting. */
function runClaude(args: string[], cb: (err: Error | null, stdout: string) => void) {
  const { cmd, shell } = claudeBin();
  execFile(cmd, args, { timeout: 20000, shell, windowsHide: true }, (err, stdout) => cb(err, String(stdout)));
}

type Login = { proc: ChildProcess; url?: string; error?: string; timer?: NodeJS.Timeout };
let login: Login | undefined;
let account: ClaudeAccount = { loggedIn: false, checking: true };
let onChange: (a: ClaudeAccount) => void = () => {};

export function watchAccount(cb: (a: ClaudeAccount) => void) {
  onChange = cb;
}

function publish(next: ClaudeAccount) {
  account = next;
  onChange(account);
}

const withLogin = (a: ClaudeAccount): ClaudeAccount => {
  const { login: _, ...rest } = a;
  return login ? { ...rest, login: { url: login.url, error: login.error } } : rest;
};

export function currentAccount(): ClaudeAccount {
  return account;
}

export function refreshAccount(): Promise<ClaudeAccount> {
  return new Promise((resolve) => {
    runClaude(['auth', 'status', '--json'], (err, stdout) => {
      let next: ClaudeAccount = { loggedIn: false };
      try {
        const s = JSON.parse(stdout);
        next = { loggedIn: !!s.loggedIn, email: s.email, plan: s.subscriptionType, method: s.authMethod };
      } catch {
        if (err) next.error = 'Could not run Claude. Run npm run studio:setup again.';
      }
      publish(withLogin(next));
      resolve(account);
    });
  });
}

/**
 * Start `claude auth login`. It opens claude.ai in this computer's browser and finishes by itself once the editor
 * signs in; the link it prints and the paste-code input cover the case where that tab never opened or can't call back.
 */
export function startLogin() {
  if (login) return;
  const { cmd, shell } = claudeBin();
  const proc = spawn(cmd, ['auth', 'login', '--claudeai'], { stdio: ['pipe', 'pipe', 'pipe'], shell, windowsHide: true });
  const mine: Login = { proc };
  login = mine;
  const fail = (error: string) => {
    if (login !== mine) return;
    mine.error = error;
    publish(withLogin(account));
  };
  // No sign-in link after 20 s means claude never got going; say so instead of waiting forever.
  mine.timer = setTimeout(() => !mine.url && fail('Claude sign-in did not start. Press Cancel and try again; if it keeps failing, run npm install in studio/ again.'), 20000);
  let out = '';
  const read = (b: Buffer) => {
    out += b.toString();
    const url = /https:\/\/\S*oauth\/authorize\S*/.exec(out)?.[0];
    if (url && login === mine && !mine.url) {
      mine.url = url;
      publish(withLogin(account));
    }
  };
  proc.stdout!.on('data', read);
  proc.stderr!.on('data', read);
  proc.stdin!.on('error', () => {}); // writing a code after claude exited must not crash the server
  proc.on('error', (e) => fail(`Could not start Claude sign-in (${e.message}). Run npm install in studio/ again.`));
  proc.on('exit', (code) => {
    clearTimeout(mine.timer);
    if (login !== mine) return;
    // A failed login that printed no link: keep the panel up with the reason until the editor presses Cancel.
    if (code && !mine.url) return fail(`Claude sign-in stopped: ${out.trim().split('\n').pop() || `exit code ${code}`}`);
    login = undefined;
    refreshAccount();
  });
  publish(withLogin(account));
}

/** The code claude.ai shows after signing in, for when the browser could not hand it back on its own. */
export function submitCode(code: string) {
  if (login?.proc.stdin?.writable) login.proc.stdin.write(code.trim() + '\n');
}

/** Always leaves the sign-in panel, even when the claude process never started or already exited. */
export function cancelLogin() {
  if (!login) return;
  clearTimeout(login.timer);
  if (login.proc.exitCode === null && !login.proc.killed) login.proc.kill();
  login = undefined;
  refreshAccount();
}

export async function logout(): Promise<ClaudeAccount> {
  await new Promise<void>((resolve) => runClaude(['auth', 'logout'], () => resolve()));
  const after = await refreshAccount();
  if (after.loggedIn) throw new Error('Could not sign out of Claude. Try again.');
  return after;
}
