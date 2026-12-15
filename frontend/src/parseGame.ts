import { Chess } from "chess.js";

export function parseGame(pgn: string, finalFen?: string) {
  const chess = new Chess();
  chess.loadPgn(pgn);
  // Chess.com can include an en passant target even if no pawn can capture.
  if (finalFen && new Chess(finalFen).fen() !== chess.fen())
    throw Error("Final position differs from archive");
  const headers = chess.getHeaders();
  const moves = chess.history({ verbose: true });
  const stamps = Array.from(
    pgn.matchAll(/\[%clk\s+(\d+:\d+:\d+(?:\.\d+)?)\]/g),
    (m) => m[1].replace(/^0:/, ""),
  );
  const clocks: Record<string, string>[] = [{}];
  if (stamps.length === moves.length) {
    moves.forEach((move, i) =>
      clocks.push({ ...clocks[i], [move.color]: stamps[i] }),
    );
  }
  return { moves, clocks, headers, start: moves[0]?.before ?? chess.fen() };
}
