import { defineConfig } from "astro/config"

// stage 5 sets SITE_BASE per environment: p at the root, d and n under /d/ and /n/
export default defineConfig({
    base: process.env.SITE_BASE ?? "/",
    output: "static",
})
