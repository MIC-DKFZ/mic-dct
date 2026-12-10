// SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors.
// SPDX-License-Identifier: Apache-2.0

import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  plugins: [vue()],
  server: {
    host: "127.0.0.1",
    port: 5180,
  },
  preview: {
    host: "127.0.0.1",
    port: 4180,
  },
});
