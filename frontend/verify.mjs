import { DatabaseSync } from "node:sqlite";
import { parseGame } from "./src/parseGame.ts";
const db = new DatabaseSync("../data/tempo.sqlite3", { readOnly: true });
let checked = 0,
  moves = 0,
  failed = 0;
for (const { payload } of db.prepare("SELECT payload FROM games").iterate()) {
  const game = JSON.parse(payload);
  if (game.rules !== "chess") continue;
  try {
    const replay = parseGame(game.pgn, game.fen);
    moves += replay.moves.length;
    checked++;
  } catch (e) {
    console.error(game.url, e.message);
    failed++;
  }
}
db.close();
console.log({ checked, moves, failed });
if (failed || !checked) process.exitCode = 1;
