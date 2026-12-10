import type { ShipPlacement } from './types';

export const BOARD_SIZE = 10;

/** Must match SHIPS in backend/game.py. */
export const FLEET = [
  { name: 'Carrier', length: 5 },
  { name: 'Battleship', length: 4 },
  { name: 'Cruiser', length: 4 },
  { name: 'Submarine', length: 3 },
  { name: 'Destroyer', length: 2 },
] as const;

export const SHIP_LENGTH: Record<string, number> = Object.fromEntries(
  FLEET.map((s) => [s.name, s.length]),
);

export type Cell = readonly [row: number, col: number];

export function shipCells(p: ShipPlacement): Cell[] {
  const length = SHIP_LENGTH[p.name] ?? 0;
  return Array.from({ length }, (_, i) =>
    p.horizontal ? ([p.row, p.col + i] as const) : ([p.row + i, p.col] as const),
  );
}

export const cellKey = (row: number, col: number): string => `${row},${col}`;

/** True if `candidate` fits on the board and overlaps none of `others`. */
export function canPlace(others: ShipPlacement[], candidate: ShipPlacement): boolean {
  const taken = new Set(others.flatMap(shipCells).map(([r, c]) => cellKey(r, c)));
  return shipCells(candidate).every(
    ([r, c]) =>
      r >= 0 && r < BOARD_SIZE && c >= 0 && c < BOARD_SIZE && !taken.has(cellKey(r, c)),
  );
}

export function randomFleet(): ShipPlacement[] {
  for (;;) {
    const placed: ShipPlacement[] = [];
    let ok = true;
    for (const ship of FLEET) {
      let done = false;
      for (let attempt = 0; attempt < 200 && !done; attempt++) {
        const candidate: ShipPlacement = {
          name: ship.name,
          row: Math.floor(Math.random() * BOARD_SIZE),
          col: Math.floor(Math.random() * BOARD_SIZE),
          horizontal: Math.random() < 0.5,
        };
        if (canPlace(placed, candidate)) {
          placed.push(candidate);
          done = true;
        }
      }
      if (!done) {
        ok = false;
        break;
      }
    }
    if (ok) return placed;
  }
}

export const coordLabel = (row: number, col: number): string =>
  `${String.fromCharCode(65 + col)}${row + 1}`;
