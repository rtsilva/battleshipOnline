import { useState } from 'react';
import { MAX_NAME_LENGTH, isValidName } from '../useName';

interface LobbyProps {
  name: string;
  onNameChange: (name: string) => void;
  connected: boolean;
  initialCode: string;
  onCreate: () => void;
  onJoin: (code: string) => void;
}

export function Lobby({ name, onNameChange, connected, initialCode, onCreate, onJoin }: LobbyProps) {
  const [code, setCode] = useState(initialCode);
  const nameOk = isValidName(name);
  const ready = connected && nameOk;

  return (
    <div className="card lobby">
      <label className="name-field">
        Your username
        <input
          value={name}
          onChange={(e) => onNameChange(e.target.value)}
          placeholder="e.g. Admiral7"
          // No maxLength attribute: the browser would truncate pasted text *before* we
          // strip invalid characters, so "Al!ce 12345678" would lose valid characters.
          autoComplete="off"
          spellCheck={false}
          aria-describedby="name-hint"
        />
      </label>
      <p className="hint" id="name-hint">
        Up to {MAX_NAME_LENGTH} letters or numbers, not case sensitive. Your wins and losses are
        tracked under this name on the leaderboard.
      </p>

      <div className="lobby-actions">
        <div>
          <h3>Start a game</h3>
          <p className="hint">You get a 4-letter code to send to your opponent.</p>
          <button type="button" className="primary" disabled={!ready} onClick={onCreate}>
            Create game
          </button>
        </div>
        <div>
          <h3>Join a game</h3>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (ready && code.trim()) onJoin(code);
            }}
          >
            <input
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="CODE"
              maxLength={4}
              aria-label="Game code"
              autoCapitalize="characters"
              autoComplete="off"
              spellCheck={false}
            />
            <button type="submit" className="primary" disabled={!ready || code.trim().length < 4}>
              Join
            </button>
          </form>
        </div>
      </div>
      {!nameOk && <p className="hint">Enter a username to play.</p>}
    </div>
  );
}
