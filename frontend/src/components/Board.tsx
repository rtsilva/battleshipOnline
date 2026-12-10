import { BOARD_SIZE, coordLabel } from '../fleet';

interface BoardProps {
  title: string;
  /** CSS classes for a cell, e.g. "ship", "hit", "miss". */
  cellClass: (row: number, col: number) => string;
  onCellClick?: (row: number, col: number) => void;
  onCellHover?: (row: number, col: number) => void;
  onBoardLeave?: () => void;
}

const INDEXES = Array.from({ length: BOARD_SIZE }, (_, i) => i);

export function Board({ title, cellClass, onCellClick, onCellHover, onBoardLeave }: BoardProps) {
  return (
    <section className="board-wrap" aria-label={title}>
      <h3>{title}</h3>
      <div className="board" onMouseLeave={onBoardLeave}>
        <div className="corner" />
        {INDEXES.map((c) => (
          <div key={`h${c}`} className="axis">
            {String.fromCharCode(65 + c)}
          </div>
        ))}
        {INDEXES.map((r) => (
          <div key={`r${r}`} className="board-row">
            <div className="axis">{r + 1}</div>
            {INDEXES.map((c) => (
              <button
                key={c}
                type="button"
                className={`cell ${cellClass(r, c)}`}
                aria-label={coordLabel(r, c)}
                disabled={!onCellClick}
                onClick={() => onCellClick?.(r, c)}
                onMouseEnter={() => onCellHover?.(r, c)}
              />
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}
