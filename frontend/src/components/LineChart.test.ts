import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import LineChart from './LineChart.vue'

const HOURS = [0, 1, 2, 3]
const VALUES = [1.0, 1.2, 2.0, 3.0]

describe('LineChart', () => {
  it('renders one polyline point per sample', () => {
    const wrapper = mount(LineChart, { props: { hours: HOURS, values: VALUES } })
    const points = wrapper.get('polyline.series').attributes('points')!.trim()
    expect(points.split(/\s+/)).toHaveLength(HOURS.length)
  })

  it('draws the threshold line when given', () => {
    const wrapper = mount(LineChart, {
      props: { hours: HOURS, values: VALUES, threshold: 2.5 },
    })
    expect(wrapper.find('line.threshold').exists()).toBe(true)
  })

  it('omits the threshold line when not given', () => {
    const wrapper = mount(LineChart, { props: { hours: HOURS, values: VALUES } })
    expect(wrapper.find('line.threshold').exists()).toBe(false)
  })

  it('renders an explicit empty notice for an empty series, not a blank chart', () => {
    const wrapper = mount(LineChart, { props: { hours: [], values: [] } })
    expect(wrapper.text()).toContain('no data')
  })
})
