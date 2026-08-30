import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import StatusPill from './StatusPill.vue'

describe('StatusPill', () => {
  it.each([
    ['ok', 'pill-ok'],
    ['alert', 'pill-alert'],
    ['no-data', 'pill-no-data'],
    ['pending', 'pill-pending'],
    ['approved', 'pill-approved'],
    ['rejected', 'pill-rejected'],
  ])('renders %s with its own class and label', (status, cls) => {
    const wrapper = mount(StatusPill, { props: { status } })
    expect(wrapper.text()).toBe(status)
    expect(wrapper.classes()).toContain(cls)
  })

  it('no-data must not look like ok', () => {
    const ok = mount(StatusPill, { props: { status: 'ok' } })
    const noData = mount(StatusPill, { props: { status: 'no-data' } })
    expect(ok.classes()).not.toEqual(noData.classes())
  })
})
