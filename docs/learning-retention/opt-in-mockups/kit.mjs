// Loads the canonical character pack: the only source of the Panda.
import { readFileSync } from "node:fs"; import vm from "node:vm";
const ctx = vm.createContext({ window: {} });
vm.runInContext(readFileSync(new URL("../../../app/static/assets/characters/hsk-character-pack.js", import.meta.url), "utf8"), ctx);
export const H = ctx.window.HSKCharacters;
