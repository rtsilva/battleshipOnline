import { SERVER_URL } from './config';
import type { Profile, Standing } from './types';

export class NotFoundError extends Error {}

async function request<T>(path: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${SERVER_URL}${path}`);
  } catch {
    throw new Error('Cannot reach the server. It may be waking up, so try again in a moment.');
  }
  const body: unknown = await res.json().catch(() => null);
  if (res.status === 404) throw new NotFoundError('Not found');
  if (!res.ok) {
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${res.status})`);
  }
  return body as T;
}

export const fetchLeaderboard = (): Promise<Standing[]> => request('/api/leaderboard');

export const fetchProfile = (username: string): Promise<Profile> =>
  request(`/api/players/${encodeURIComponent(username)}`);
