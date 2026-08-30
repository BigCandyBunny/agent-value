import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import CostMeter from './CostMeter.vue'

describe('CostMeter', () => {
  it('shows call count and formatted NOK total', () => {
    const wrapper = mount(CostMeter, { props: { calls: 2, totalNok: '0.18' } })
    expect(wrapper.text()).toContain('2 calls')
    expect(wrapper.text()).toContain('0.1800 kr')
  })

  it('shows zero state explicitly', () => {
    const wrapper = mount(CostMeter, { props: { calls: 0, totalNok: '0' } })
    expect(wrapper.text()).toContain('0 calls')
  })
})
