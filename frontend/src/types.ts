export interface ShipPlacement {
  name: string;
  row: number;
  col: number;
  horizontal: boolean;
}

export interface Shot {
  row: number;
  col: number;
  hit: boolean;
  sunk: string | null;
}

export interface LastShot extends Shot {
  by: 'you' | 'opponent';
}

export type Phase = 'waiting' | 'placing' | 'playing' | 'over';

/** Personalised snapshot sent by the server after every change. */
export interface GameState {
  type: 'state';
  code: string;
  seat: number;
  phase: Phase;
  yourName: string;
  opponentName: string | null;
  /** True once a finished game has been saved to the leaderboard. */
  matchSaved: boolean;
  opponentJoined: boolean;
  opponentConnected: boolean;
  youReady: boolean;
  opponentReady: boolean;
  yourTurn: boolean;
  myShips: ShipPlacement[];
  shotsFired: Shot[];
  shotsReceived: Shot[];
  lastShot: LastShot | null;
  winner: 'you' | 'opponent' | null;
  opponentShips: ShipPlacement[];
  rematch: { you: boolean; opponent: boolean };
}

export interface Standing {
  rank: number;
  username: string;
  wins: number;
  losses: number;
  games: number;
  winRate: number;
}

export interface MatchRecord {
  id: number;
  result: 'win' | 'loss';
  opponent: string;
  yourShots: number;
  opponentShots: number;
  durationSeconds: number;
  playedAt: string;
}

export interface Profile {
  username: string;
  wins: number;
  losses: number;
  games: number;
  winRate: number;
  history: MatchRecord[];
}
