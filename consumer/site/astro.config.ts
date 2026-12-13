import { defineConfig } from "astro/config"

import { basePath } from "./src/base-path.ts"

export default defineConfig({
    base: basePath(process.env.ENV ?? "d"),
    output: "static",
})
