import { defineConfig } from "astro/config"

// the site leaf's `build` passes the base path as `--base`
export default defineConfig({
    output: "static",
})
