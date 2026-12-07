export type Profile = { id: string; email: string; name: string; role: 'STUDENT' | 'TEACHER' };
type Tokens = { accessToken: string; expiresIn: number; user: Profile };
let access = '';
let pending: Promise<Profile | null> | null = null;
let current: Profile | null = null;
let identityRevision = 0;
let pendingRevision = -1;
let csrfPending: Promise<string> | null = null;
const listeners = new Set<(user: Profile | null) => void>();
const channel = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('tutor-auth') : null;
function update(data: Tokens | null, broadcast = true) {
  if (current?.id !== data?.user.id) identityRevision++;
  access = data?.accessToken ?? ''; current = data?.user ?? null;
  listeners.forEach((listener) => listener(current));
  if (broadcast) channel?.postMessage(data);
}
channel?.addEventListener('message', (event: MessageEvent<Tokens | null>) => update(event.data, false));
export function subscribe(listener: (user: Profile | null) => void) {
  listeners.add(listener); listener(current); return () => { listeners.delete(listener); };
}
function csrf(): Promise<string> {
  if (csrfPending) return csrfPending;
  const run = async () => {
    const response = await fetch('/api/v1/auth/csrf', { credentials: 'same-origin', cache: 'no-store' });
    if (!response.ok) throw new Error('서비스에 연결할 수 없습니다.');
    const body: { token: string } = await response.json(); return body.token;
  };
  csrfPending = (navigator.locks ? navigator.locks.request('tutor-csrf', run) : run()).finally(() => { csrfPending = null; });
  return csrfPending;
}
function sameIdentity(revision: number) {
  if (revision !== identityRevision) throw new ApiError(409, '계정이 변경되어 이전 요청을 중단했습니다.');
}
async function raw(path: string, method = 'GET', body?: unknown, revision = identityRevision): Promise<Response> {
  sameIdentity(revision);
  const credential = access;
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (method !== 'GET') headers['X-XSRF-TOKEN'] = await csrf();
  sameIdentity(revision);
  if (credential && !path.startsWith('/auth/')) headers.Authorization = `Bearer ${credential}`;
  return fetch(`/api/v1${path}`, { method, headers, credentials: 'same-origin', cache: 'no-store', body: body === undefined ? undefined : JSON.stringify(body) });
}
export function refresh(): Promise<Profile | null> {
  const revision = identityRevision, owner = current?.id;
  if (pending && pendingRevision === revision) return pending;
  const run = async () => {
    const response = await raw('/auth/refresh', 'POST', undefined, revision);
    sameIdentity(revision);
    if (response.status === 401) { update(null); return null; }
    if (!response.ok) throw new Error('로그인 상태를 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.');
    const data: Tokens = await response.json(); sameIdentity(revision);
    if (owner && data.user.id !== owner) throw new ApiError(409, '계정이 변경되었습니다. 다시 로그인해 주세요.');
    update(data); return data.user;
  };
  pendingRevision = revision;
  const request = (navigator.locks ? navigator.locks.request('tutor-refresh', run) : run()).finally(() => { if (pending === request) pending = null; });
  pending = request;
  return pending;
}
export class ApiError extends Error { constructor(public readonly status: number, message: string) { super(message); } }
export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const revision = identityRevision, bound = !path.startsWith('/auth/') || path === '/auth/logout';
  let response = await raw(path, method, body, revision);
  if (bound) sameIdentity(revision);
  if (response.status === 401 && !path.startsWith('/auth/')) {
    if (await refresh()) { sameIdentity(revision); response = await raw(path, method, body, revision); }
  }
  if (bound) sameIdentity(revision);
  if (!response.ok) {
    const messages: Record<number, string> = { 400: '입력 형식과 비밀번호 조건을 확인해 주세요.', 401: '로그인 정보가 올바르지 않거나 세션이 만료되었습니다.', 403: '권한 또는 초대 정보를 확인해 주세요.', 404: '접근할 수 있는 항목이 없습니다.', 409: '이미 처리되었거나 현재 상태에서 진행할 수 없습니다.', 429: '요청이 많습니다. 잠시 후 다시 시도해 주세요.', 503: '서비스 연결이 원활하지 않습니다. 잠시 후 다시 시도해 주세요.' };
    throw new ApiError(response.status, messages[response.status] ?? '요청을 처리할 수 없습니다.');
  }
  const data = response.status === 204 ? undefined as T : await response.json() as T;
  if (bound) sameIdentity(revision);
  return data;
}
export async function login(email: string, password: string) { const data = await api<Tokens>('/auth/login', 'POST', { email, password }); update(data); }
export async function logout() { const revision = identityRevision; await api<void>('/auth/logout', 'POST'); sameIdentity(revision); update(null); }
export function clearSession() { update(null); }
export function accessToken() { return access; }
