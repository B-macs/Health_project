// The sounds as numbers (WP-42): the bells' signal is how many strikes.
import { describe, expect, it } from 'vitest'
import { BELLS, REST_OVER } from './soundFiles'

describe('the recipes', () => {
  it('a bell says what comes next by how many strikes, each one lower', () => {
    expect(BELLS.continue).toHaveLength(1)
    expect(BELLS.switch).toHaveLength(2)
    expect(BELLS.finish).toHaveLength(3)
    expect(BELLS.done).toHaveLength(4)
    for (const strikes of [BELLS.switch, BELLS.finish, BELLS.done]) {
      for (let i = 1; i < strikes.length; i += 1) expect(strikes[i].root).toBeLessThan(strikes[i - 1].root)
    }
  })

  it("the rest's end rises, so it is never the hold's swap", () => {
    expect(REST_OVER).toHaveLength(2)
    expect(REST_OVER[1].root).toBeGreaterThan(REST_OVER[0].root)
  })
})
