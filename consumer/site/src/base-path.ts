const ENVS = ["d", "n", "p"]

/** The path the site is served under in `env`: `p` at the root, `d` and `n` under their own folder. */
export function basePath(env: string): string {
    if (!ENVS.includes(env)) {
        throw new Error(`unknown ENV ${JSON.stringify(env)}; one of ${ENVS.join(", ")}`)
    }
    return env === "p" ? "/" : `/${env}/`
}
