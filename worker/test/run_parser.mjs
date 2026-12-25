import { readFileSync } from "node:fs";
import { StalePage, extractPartialPrizeMap } from "../src/prize_map.js";

const corpus = JSON.parse(readFileSync(process.argv[2], "utf-8"));
const days = process.argv.slice(3);

function parsedFor(html, day) {
  const [year, month, date] = day.split("-").map(Number);
  try {
    return extractPartialPrizeMap(html, { year, month, day: date });
  } catch (error) {
    if (!(error instanceof StalePage)) throw error;
    return { stale: error.shown };
  }
}

const out = {};
for (const [name, html] of Object.entries(corpus)) {
  out[name] = { any: extractPartialPrizeMap(html) };
  for (const day of days) out[name][day] = parsedFor(html, day);
}
process.stdout.write(JSON.stringify(out, null, 2));
