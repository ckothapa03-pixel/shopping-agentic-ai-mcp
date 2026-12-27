// The Python media importer is the single authoritative implementation.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { resolve, dirname } from "node:path";
import { existsSync } from "node:fs";
const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const source = process.argv[2];
if (!source) throw new Error("Usage: npm run import:media -- <original project folder>");
const localPython = resolve(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const python = process.env.SHOPWISE_PYTHON || (existsSync(localPython) ? localPython : "python");
const result = spawnSync(python,[resolve(root,"tools/import_media.py"),"--source",source],{stdio:"inherit"});
if (result.error) throw result.error;
process.exit(result.status ?? 1);
