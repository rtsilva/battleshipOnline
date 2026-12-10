import { useState } from 'react';
import './App.css';
import { Battle } from './components/Battle';
import { Leaderboard } from './components/Leaderboard';
import { Lobby } from './components/Lobby';
import { ProfileView } from './components/ProfileView';
import { ShipPlacer } from './components/ShipPlacer';
import { useGame } from './useGame';
import { isValidName, useName } from './useName';

type Tab = 'play' | 'leaderboard' | 'profile';

const initialJoinCode = (): string =>
  (new URLSearchParams(window.location.search).get('join') ?? '').toUpperCase().slice(0, 4);

function inviteLink(code: string): string {
  const url = new URL(window.location.href);
  url.search = `?join=${code}`;
  url.hash = '';
  return url.toString();
}

export default function App() {
  const game = useGame();
  const [name, setName] = useName();
  const [tab, setTab] = useState<Tab>('play');
  const [profileName, setProfileName] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const { error, state } = game;
  const inGame = state !== null && state.phase !== 'over';

  const showProfile = (username: string) => {
    setProfileName(username);
    setTab('profile');
  };

  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard can be blocked on insecure origins (e.g. LAN http); the code is on screen anyway.
    }
  };

  let play: React.ReactNode;
  if (!state) {
    play = (
      <Lobby
        name={name}
        onNameChange={setName}
        connected={game.status === 'open'}
        initialCode={initialJoinCode()}
        onCreate={() => game.createRoom(name)}
        onJoin={(code) => game.joinRoom(code, name)}
      />
    );
  } else if (state.phase === 'waiting') {
    play = (
      <div className="card center">
        <h2>Waiting for an opponent</h2>
        <p>
          Playing as <strong>{state.yourName}</strong>. Share this code:
        </p>
        <div className="code">{state.code}</div>
        <div className="button-row">
          <button type="button" onClick={() => copy(state.code)}>
            {copied ? 'Copied!' : 'Copy code'}
          </button>
          <button type="button" onClick={() => copy(inviteLink(state.code))}>
            Copy invite link
          </button>
          <button type="button" onClick={game.leave}>
            Cancel
          </button>
        </div>
      </div>
    );
  } else if (state.phase === 'placing') {
    play = state.youReady ? (
      <div className="card center">
        <h2>Fleet ready</h2>
        <p>
          {state.opponentConnected
            ? `Waiting for ${state.opponentName ?? 'your opponent'} to place their ships…`
            : 'Your opponent disconnected. Waiting for them to come back…'}
        </p>
        <button type="button" onClick={game.leave}>
          Leave
        </button>
      </div>
    ) : (
      <div className="card">
        <p className="who">
          <strong>{state.yourName}</strong> vs <strong>{state.opponentName}</strong>
        </p>
        <ShipPlacer onReady={game.placeShips} />
        <button type="button" className="link" onClick={game.leave}>
          Leave game
        </button>
      </div>
    );
  } else {
    play = (
      <Battle
        game={state}
        onFire={game.fire}
        onRematch={game.rematch}
        onLeave={game.leave}
        onShowRecord={() => showProfile(state.yourName)}
      />
    );
  }

  return (
    <div className="app">
      <header>
        <h1>🚢 Battleship</h1>
        <nav aria-label="Sections">
          <button type="button" className={tab === 'play' ? 'tab active' : 'tab'} onClick={() => setTab('play')}>
            Play{inGame ? ' •' : ''}
          </button>
          <button
            type="button"
            className={tab === 'leaderboard' ? 'tab active' : 'tab'}
            onClick={() => setTab('leaderboard')}
          >
            Leaderboard
          </button>
          {isValidName(name) && (
            <button
              type="button"
              className={tab === 'profile' ? 'tab active' : 'tab'}
              onClick={() => showProfile(name)}
            >
              My record
            </button>
          )}
        </nav>
      </header>

      {game.status !== 'open' && (
        <div className="banner" role="status">
          {game.waking || game.status === 'reconnecting'
            ? 'Connecting to the server… free hosting can take up to a minute to wake up.'
            : 'Connecting…'}
        </div>
      )}
      {error && (
        <div className="banner error" role="alert" onClick={game.clearError}>
          {error}
        </div>
      )}

      <main>
        {/* Play stays mounted so tab switches never disturb a game in progress. */}
        <div hidden={tab !== 'play'}>{play}</div>
        {tab === 'leaderboard' && <Leaderboard currentUser={name} onSelect={showProfile} />}
        {tab === 'profile' && profileName && (
          <ProfileView key={profileName} username={profileName} onSelect={showProfile} />
        )}
      </main>
    </div>
  );
}
