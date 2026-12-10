import { FLEET, cellKey, coordLabel, shipCells } from '../fleet';
import type { GameState, Shot } from '../types';
import { Board } from './Board';

interface BattleProps {
  game: GameState;
  onFire: (row: number, col: number) => void;
  onRematch: () => void;
  onLeave: () => void;
  onShowRecord: () => void;
}

const shotMap = (shots: Shot[]): Map<string, Shot> =>
  new Map(shots.map((s) => [cellKey(s.row, s.col), s]));

function describeLastShot(game: GameState): string | null {
  const s = game.lastShot;
  if (!s) return null;
  const who = s.by === 'you' ? 'You' : (game.opponentName ?? 'Opponent');
  const where = coordLabel(s.row, s.col);
  if (s.sunk) return `${who} sank the ${s.sunk} at ${where}!`;
  return `${who} ${s.hit ? 'hit a ship' : 'missed'} at ${where}.`;
}

function FleetStatus({ title, sunk }: { title: string; sunk: Set<string> }) {
  return (
    <div className="fleet-status">
      <h4>{title}</h4>
      <ul>
        {FLEET.map((s) => (
          <li key={s.name} className={sunk.has(s.name) ? 'sunk-ship' : ''}>
            {s.name}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function Battle({ game, onFire, onRematch, onLeave, onShowRecord }: BattleProps) {
  const over = game.phase === 'over';
  const fired = shotMap(game.shotsFired);
  const received = shotMap(game.shotsReceived);
  const enemySunk = new Set(game.shotsFired.flatMap((s) => (s.sunk ? [s.sunk] : [])));
  const mySunk = new Set(game.shotsReceived.flatMap((s) => (s.sunk ? [s.sunk] : [])));
  const myCells = new Map(
    game.myShips.flatMap((p) => shipCells(p).map(([r, c]) => [cellKey(r, c), p.name] as const)),
  );
  const revealed = new Set(
    game.opponentShips.flatMap((p) => shipCells(p).map(([r, c]) => cellKey(r, c))),
  );
  const opponent = game.opponentName ?? 'Opponent';

  const enemyCellClass = (row: number, col: number): string => {
    const key = cellKey(row, col);
    const shot = fired.get(key);
    if (shot) return shot.hit ? 'hit' : 'miss';
    if (revealed.has(key)) return 'ship';
    return game.yourTurn ? 'target' : '';
  };

  const myCellClass = (row: number, col: number): string => {
    const key = cellKey(row, col);
    const shipName = myCells.get(key);
    const shot = received.get(key);
    const classes: string[] = [];
    if (shipName) classes.push('ship');
    if (shot) classes.push(shot.hit ? 'hit' : 'miss');
    if (shipName && mySunk.has(shipName)) classes.push('sunk');
    return classes.join(' ');
  };

  let headline: string;
  let tone = '';
  if (over) {
    headline = game.winner === 'you' ? 'You win! 🎉' : `${opponent} found all your ships. You lose.`;
    tone = game.winner === 'you' ? 'win' : 'lose';
  } else if (!game.opponentConnected) {
    headline = `${opponent} disconnected. Waiting for them to come back…`;
  } else if (game.yourTurn) {
    headline = 'Your turn: pick a cell on the enemy board.';
    tone = 'turn';
  } else {
    headline = `${opponent}'s turn…`;
  }

  const lastShot = describeLastShot(game);

  return (
    <div className="battle">
      <div className={`status ${tone}`} role="status" aria-live="polite">
        <strong>{headline}</strong>
        {lastShot && <span>{lastShot}</span>}
      </div>

      <div className="boards">
        <div>
          <Board
            title={`Enemy waters (${opponent})`}
            cellClass={enemyCellClass}
            onCellClick={
              game.phase === 'playing' && game.yourTurn && game.opponentConnected
                ? (r, c) => {
                    if (!fired.has(cellKey(r, c))) onFire(r, c);
                  }
                : undefined
            }
          />
          <FleetStatus title="Enemy ships sunk" sunk={enemySunk} />
        </div>
        <div>
          <Board title="Your fleet" cellClass={myCellClass} />
          <FleetStatus title="Your ships lost" sunk={mySunk} />
        </div>
      </div>

      {over && (
        <div className="over-actions">
          {game.matchSaved ? (
            <p className="hint">
              This match was recorded.{' '}
              <button type="button" className="link" onClick={onShowRecord}>
                View my record
              </button>
            </p>
          ) : (
            <p className="form-error" role="alert">
              This match could not be saved to the leaderboard (the database is unavailable).
            </p>
          )}
          <div className="button-row">
            <button type="button" className="primary" onClick={onRematch} disabled={game.rematch.you}>
              {game.rematch.you ? 'Waiting for opponent…' : 'Rematch'}
            </button>
            <button type="button" onClick={onLeave}>
              Leave
            </button>
          </div>
          {game.rematch.opponent && !game.rematch.you && (
            <p className="hint">{opponent} wants a rematch.</p>
          )}
        </div>
      )}
      {!over && (
        <div className="button-row">
          <button type="button" onClick={onLeave}>
            Forfeit &amp; leave
          </button>
        </div>
      )}
    </div>
  );
}
