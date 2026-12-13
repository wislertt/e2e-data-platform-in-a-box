import assert from "node:assert/strict"
import { test } from "node:test"

import { basePath } from "../src/base-path.ts"

test("p serves at the root, and d and n under their own path", () => {
    assert.equal(basePath("p"), "/")
    assert.equal(basePath("n"), "/n/")
    assert.equal(basePath("d"), "/d/")
})

test("an unknown environment fails", () => {
    assert.throws(() => basePath("x"), /x/)
})
