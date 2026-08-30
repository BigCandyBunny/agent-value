import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import DistributionCompare from './DistributionCompare.vue'

const BASELINE = { mean: 14_200_000, p5: 11_000_000, p50: 14_100_000, p95: 17_500_000 }
const SHOCKED = { mean: 12_400_000, p5: 8_900_000, p50: 12_300_000, p95: 15_800_000 }

function mounted() {
  return mount(DistributionCompare, {
    props: { baseline: BASELINE, shocked: SHOCKED },
  })
}

describe('DistributionCompare', () => {
  it('renders one interval per series with a mean marker', () => {
    const wrapper = mounted()
    expect(wrapper.findAll('rect.interval')).toHaveLength(2)
    expect(wrapper.findAll('line.mean-marker')).toHaveLength(2)
  })

  it('has a legend naming both series', () => {
    const text = mounted().text()
    expect(text).toContain('baseline')
    expect(text).toContain('shocked')
  })

  it('direct-labels the means in MNOK', () => {
    const text = mounted().text()
    expect(text).toContain('14.2 MNOK')
    expect(text).toContain('12.4 MNOK')
  })

  it('shocked interval sits left of baseline when margin falls', () => {
    const wrapper = mounted()
    const [baseRect, shockRect] = wrapper.findAll('rect.interval')
    expect(Number(shockRect!.attributes('x'))).toBeLessThan(Number(baseRect!.attributes('x')))
  })
})
