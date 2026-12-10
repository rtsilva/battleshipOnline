import { useCallback, useEffect, useRef, useState } from 'react';
import { WS_URL } from './config';
import type { GameState, ShipPlacement } from './types';

export type ConnectionStatus = 'connecting' | 'open' | 'reconnecting';

interface StoredSeat {
  code: string;
  token: string;
}

// sessionStorage (not localStorage) so two tabs on one machine can be two players.
const SEAT_KEY = 'battleship.seat';
const REJOIN_FAILED = 'Could not rejoin that game';

function loadSeat(): StoredSeat | null {
  try {
    const raw = sessionStorage.getItem(SEAT_KEY);
    return raw ? (JSON.parse(raw) as StoredSeat) : null;
  } catch {
    return null;
  }
}

function saveSeat(seat: StoredSeat | null): void {
  try {
    if (seat) sessionStorage.setItem(SEAT_KEY, JSON.stringify(seat));
    else sessionStorage.removeItem(SEAT_KEY);
  } catch {
    // Storage can be blocked (private mode); the game still works, just without reconnect.
  }
}

type ClientMessage =
  | { type: 'create_room'; username: string }
  | { type: 'join_room'; code: string; username: string }
  | { type: 'rejoin'; code: string; token: string }
  | { type: 'place_ships'; ships: ShipPlacement[] }
  | { type: 'fire'; row: number; col: number }
  | { type: 'forfeit' }
  | { type: 'rematch' }
  | { type: 'ping' };

type ServerMessage =
  | { type: 'joined'; code: string; token: string; seat: number }
  | { type: 'pong' }
  | { type: 'error'; message: string }
  | GameState;

export interface GameConnection {
  status: ConnectionStatus;
  /** True when connecting is taking long (free hosting waking from sleep). */
  waking: boolean;
  state: GameState | null;
  error: string | null;
  createRoom: (username: string) => void;
  joinRoom: (code: string, username: string) => void;
  placeShips: (ships: ShipPlacement[]) => void;
  fire: (row: number, col: number) => void;
  rematch: () => void;
  leave: () => void;
  clearError: () => void;
}

export function useGame(): GameConnection {
  const [status, setStatus] = useState<ConnectionStatus>('connecting');
  const [waking, setWaking] = useState(false);
  const [state, setState] = useState<GameState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const phaseRef = useRef<GameState['phase'] | null>(null);

  useEffect(() => {
    let closedByUs = false;
    let attempt = 0;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let pingTimer: ReturnType<typeof setInterval> | undefined;
    let slowTimer: ReturnType<typeof setTimeout> | undefined;
    let ws: WebSocket | null = null;

    const open = () => {
      ws = new WebSocket(WS_URL);
      wsRef.current = ws;
      const socket = ws;
      slowTimer = setTimeout(() => setWaking(true), 4000);

      socket.onopen = () => {
        clearTimeout(slowTimer);
        setWaking(false);
        attempt = 0;
        setStatus('open');
        const seat = loadSeat();
        if (seat) socket.send(JSON.stringify({ type: 'rejoin', ...seat } satisfies ClientMessage));
        // Keeps the connection from being dropped by idle timeouts on hosting proxies.
        pingTimer = setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: 'ping' } satisfies ClientMessage));
          }
        }, 25_000);
      };

      socket.onmessage = (event: MessageEvent<string>) => {
        const msg = JSON.parse(event.data) as ServerMessage;
        if (msg.type === 'joined') {
          saveSeat({ code: msg.code, token: msg.token });
        } else if (msg.type === 'state') {
          phaseRef.current = msg.phase;
          setState(msg);
        } else if (msg.type === 'error') {
          if (msg.message === REJOIN_FAILED) {
            saveSeat(null);
            phaseRef.current = null;
            setState(null);
          } else {
            setError(msg.message);
          }
        }
      };

      socket.onclose = () => {
        clearInterval(pingTimer);
        clearTimeout(slowTimer);
        if (closedByUs) return;
        setStatus('reconnecting');
        attempt += 1;
        retryTimer = setTimeout(open, Math.min(1000 * attempt, 5000));
      };
    };

    open();
    return () => {
      closedByUs = true;
      clearTimeout(retryTimer);
      clearTimeout(slowTimer);
      clearInterval(pingTimer);
      ws?.close();
    };
  }, []);

  // Errors are transient toasts.
  useEffect(() => {
    if (!error) return;
    const t = setTimeout(() => setError(null), 5000);
    return () => clearTimeout(t);
  }, [error]);

  const send = useCallback((msg: ClientMessage) => {
    const ws = wsRef.current;
    if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify(msg));
    else setError('Not connected to the server yet. Please wait a moment.');
  }, []);

  return {
    status,
    waking,
    state,
    error,
    createRoom: (username) => send({ type: 'create_room', username }),
    joinRoom: (code, username) =>
      send({ type: 'join_room', code: code.trim().toUpperCase(), username }),
    placeShips: (ships) => send({ type: 'place_ships', ships }),
    fire: (row, col) => send({ type: 'fire', row, col }),
    rematch: () => send({ type: 'rematch' }),
    // The server pins a socket to its room, so leaving = drop the socket; the
    // close handler reconnects with no stored seat, giving a clean lobby.
    // Leaving a game in progress forfeits it (a loss), so players cannot dodge one.
    leave: () => {
      const ws = wsRef.current;
      if (phaseRef.current === 'playing' && ws?.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'forfeit' } satisfies ClientMessage));
      }
      saveSeat(null);
      phaseRef.current = null;
      setState(null);
      ws?.close();
    },
    clearError: () => setError(null),
  };
}
