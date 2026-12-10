import { useEffect, useState } from 'react';
import { FLEET, SHIP_LENGTH, canPlace, cellKey, randomFleet, shipCells, type Cell } from '../fleet';
import type { ShipPlacement } from '../types';
import { Board } from './Board';

interface ShipPlacerProps {
  onReady: (ships: ShipPlacement[]) => void;
}

const nextUnplaced = (placed: ShipPlacement[]): string | null =>
  FLEET.find((s) => !placed.some((p) => p.name === s.name))?.name ?? null;

export function ShipPlacer({ onReady }: ShipPlacerProps) {
  const [placed, setPlaced] = useState<ShipPlacement[]>([]);
  const [selected, setSelected] = useState<string | null>(FLEET[0].name);
  const [horizontal, setHorizontal] = useState(true);
  const [hover, setHover] = useState<Cell | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === 'r') setHorizontal((h) => !h);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const shipAt = (row: number, col: number): ShipPlacement | undefined =>
    placed.find((p) => shipCells(p).some(([r, c]) => r === row && c === col));

  const candidate: ShipPlacement | null =
    selected && hover ? { name: selected, row: hover[0], col: hover[1], horizontal } : null;
  const candidateValid = candidate ? canPlace(placed, candidate) : false;
  const previewCells = new Set(candidate ? shipCells(candidate).map(([r, c]) => cellKey(r, c)) : []);

  const pickUp = (ship: ShipPlacement) => {
    setPlaced((list) => list.filter((p) => p.name !== ship.name));
    setSelected(ship.name);
    setHorizontal(ship.horizontal);
  };

  const handleCell = (row: number, col: number) => {
    const existing = shipAt(row, col);
    if (existing) {
      pickUp(existing);
      return;
    }
    if (!selected) return;
    const next: ShipPlacement = { name: selected, row, col, horizontal };
    if (!canPlace(placed, next)) return;
    const list = [...placed, next];
    setPlaced(list);
    setSelected(nextUnplaced(list));
  };

  const cellClass = (row: number, col: number): string => {
    const classes: string[] = [];
    if (shipAt(row, col)) classes.push('ship');
    if (previewCells.has(cellKey(row, col))) classes.push(candidateValid ? 'preview' : 'invalid');
    return classes.join(' ');
  };

  const randomize = () => {
    setPlaced(randomFleet());
    setSelected(null);
  };

  const clear = () => {
    setPlaced([]);
    setSelected(FLEET[0].name);
  };

  const allPlaced = placed.length === FLEET.length;

  return (
    <div className="placer">
      <Board
        title="Place your fleet"
        cellClass={cellClass}
        onCellClick={handleCell}
        onCellHover={(r, c) => setHover([r, c])}
        onBoardLeave={() => setHover(null)}
      />
      <div className="placer-side">
        <ul className="fleet-list">
          {FLEET.map((ship) => {
            const isPlaced = placed.find((p) => p.name === ship.name);
            return (
              <li key={ship.name}>
                <button
                  type="button"
                  className={`fleet-item${selected === ship.name ? ' active' : ''}`}
                  onClick={() => (isPlaced ? pickUp(isPlaced) : setSelected(ship.name))}
                >
                  <span>{ship.name}</span>
                  <span className="pegs">
                    {Array.from({ length: SHIP_LENGTH[ship.name] }, (_, i) => (
                      <i key={i} />
                    ))}
                  </span>
                  <span className="check">{isPlaced ? '✓' : ''}</span>
                </button>
              </li>
            );
          })}
        </ul>
        <p className="hint">
          Click a ship, then click the board. Press <kbd>R</kbd> to rotate (
          {horizontal ? 'horizontal' : 'vertical'}). Click a placed ship to move it.
        </p>
        <div className="button-row">
          <button type="button" onClick={() => setHorizontal((h) => !h)}>
            Rotate
          </button>
          <button type="button" onClick={randomize}>
            Randomize
          </button>
          <button type="button" onClick={clear} disabled={placed.length === 0}>
            Clear
          </button>
        </div>
        <button
          type="button"
          className="primary"
          disabled={!allPlaced}
          onClick={() => onReady(placed)}
        >
          Ready
        </button>
      </div>
    </div>
  );
}
