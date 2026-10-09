import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

export const DATA_DIR =
  process.env.DATA_DIR ?? join(dirname(fileURLToPath(import.meta.url)), "..", "..", "data");
