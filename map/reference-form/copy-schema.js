// SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors.
// SPDX-License-Identifier: Apache-2.0

// Keeps the repo's single canonical schema as the only source of truth: this copies it into
// public/ (Vite's static-asset folder) before every dev run and build, instead of maintaining a
// second, hand-synced copy inside the reference form.
import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const source = join(here, "..", "map-schema.json");
const destDir = join(here, "public");
const dest = join(destDir, "map-schema.json");

mkdirSync(destDir, { recursive: true });
copyFileSync(source, dest);
console.log(`Copied schema: ${source} -> ${dest}`);
