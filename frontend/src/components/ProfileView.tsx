import { useEffect, useState } from 'react';
import { NotFoundError, fetchProfile } from '../api';
import { formatDate, formatDuration, formatPercent } from '../format';
import type { Profile } from '../types';

interface ProfileViewProps {
  username: string;
  onSelect: (username: string) => void;
}

type Load =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; profile: Profile };

/** Render with key={username} so switching players resets the loading state. */
export function ProfileView({ username, onSelect }: ProfileViewProps) {
  const [load, setLoad] = useState<Load>({ status: 'loading' });

  useEffect(() => {
    let cancelled = false;
    fetchProfile(username)
      .then((profile) => !cancelled && setLoad({ status: 'ready', profile }))
      .catch((err: unknown) => {
        if (cancelled) return;
        setLoad(
          err instanceof NotFoundError
            ? { status: 'error', message: `${username} has not finished a match yet.` }
            : { status: 'error', message: err instanceof Error ? err.message : 'Failed to load' },
        );
      });
    return () => {
      cancelled = true;
    };
  }, [username]);

  if (load.status === 'loading') return <div className="card">Loading… (the server may be waking up)</div>;
  if (load.status === 'error') return <div className="card">{load.message}</div>;

  const { profile } = load;
  return (
    <div className="card">
      <h2>{profile.username}</h2>
      <div className="record">
        <div>
          <span className="big">{profile.wins}</span> wins
        </div>
        <div>
          <span className="big">{profile.losses}</span> losses
        </div>
        <div>
          <span className="big">{profile.games ? formatPercent(profile.winRate) : '-'}</span> win rate
        </div>
      </div>

      <h3>Match history</h3>
      {profile.history.length === 0 ? (
        <p>No matches yet.</p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Result</th>
              <th>Opponent</th>
              <th>Shots (you / them)</th>
              <th>Length</th>
              <th>Played</th>
            </tr>
          </thead>
          <tbody>
            {profile.history.map((m) => (
              <tr key={m.id}>
                <td className={m.result === 'win' ? 'win' : 'lose'}>{m.result === 'win' ? 'Win' : 'Loss'}</td>
                <td>
                  <button type="button" className="link" onClick={() => onSelect(m.opponent)}>
                    {m.opponent}
                  </button>
                </td>
                <td>
                  {m.yourShots} / {m.opponentShots}
                </td>
                <td>{formatDuration(m.durationSeconds)}</td>
                <td>{formatDate(m.playedAt)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
