import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import TornadoChart from './TornadoChart.vue'

const TORNADO = {
  demand_volume: -80_000,
  energy_spot_price: -1_700_000,
  other_variable_cost: 20_000,
}

function mounted() {
  return mount(TornadoChart, { props: { tornado: TORNADO } })
}

describe('TornadoChart', () => {
  it('renders one bar per variable, sorted by magnitude descending', () => {
    const wrapper = mounted()
    const rows = wrapper.findAll('.tornado-row')
    expect(rows).toHaveLength(3)
    expect(rows[0]!.text()).toContain('energy_spot_price')
    expect(rows[2]!.text()).toContain('other_variable_cost')
  })

  it('signs bars with diverging classes', () => {
    const wrapper = mounted()
    expect(wrapper.findAll('rect.bar-negative')).toHaveLength(2)
    expect(wrapper.findAll('rect.bar-positive')).toHaveLength(1)
  })

  it('labels each bar with its MNOK value', () => {
    const text = mounted().text()
    expect(text).toContain('-1.7 MNOK')
    expect(text).toContain('0.0 MNOK')
  })

  it('renders an explicit empty notice for an empty tornado', () => {
    const wrapper = mount(TornadoChart, { props: { tornado: {} } })
    expect(wrapper.text()).toContain('no sensitivity data')
  })
})
