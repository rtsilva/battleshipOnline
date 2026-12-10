import { useEffect, useState } from 'react';
import { fetchLeaderboard } from '../api';
import { formatPercent } from '../format';
import type { Standing } from '../types';

interface LeaderboardProps {
  /** Highlighted row, matched case-insensitively. */
  currentUser: string;
  onSelect: (username: string) => void;
}

type Load =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; rows: Standing[] };

export function Leaderboard({ currentUser, onSelect }: LeaderboardProps) {
  const [load, setLoad] = useState<Load>({ status: 'loading' });

  useEffect(() => {
    let cancelled = false;
    fetchLeaderboard()
      .then((rows) => !cancelled && setLoad({ status: 'ready', rows }))
      .catch(
        (err: unknown) =>
          !cancelled &&
          setLoad({ status: 'error', message: err instanceof Error ? err.message : 'Failed to load' }),
      );
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="card">
      <h2>Leaderboard</h2>
      {load.status === 'loading' && <p>Loading… (the server may be waking up)</p>}
      {load.status === 'error' && <p className="form-error">{load.message}</p>}
      {load.status === 'ready' &&
        (load.rows.length === 0 ? (
          <p>No matches recorded yet. Finish a game to get on the board.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>#</th>
                <th>Player</th>
                <th>Wins</th>
                <th>Losses</th>
                <th>Win rate</th>
              </tr>
            </thead>
            <tbody>
              {load.rows.map((row) => (
                <tr key={row.username} className={row.username.toLowerCase() === currentUser.toLowerCase() ? 'me' : ''}>
                  <td>{row.rank}</td>
                  <td>
                    <button type="button" className="link" onClick={() => onSelect(row.username)}>
                      {row.username}
                    </button>
                  </td>
                  <td>{row.wins}</td>
                  <td>{row.losses}</td>
                  <td>{formatPercent(row.winRate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ))}
    </div>
  );
}
