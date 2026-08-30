import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import HitlGate from './HitlGate.vue'

describe('HitlGate', () => {
  it('emits decide(approved) when approve is clicked on a pending draft', async () => {
    const wrapper = mount(HitlGate, { props: { status: 'pending' } })
    await wrapper.get('button.approve').trigger('click')
    expect(wrapper.emitted('decide')).toEqual([['approved']])
  })

  it('emits decide(rejected) when reject is clicked', async () => {
    const wrapper = mount(HitlGate, { props: { status: 'pending' } })
    await wrapper.get('button.reject').trigger('click')
    expect(wrapper.emitted('decide')).toEqual([['rejected']])
  })

  it('renders no buttons once decided — the gate closes', () => {
    const wrapper = mount(HitlGate, { props: { status: 'approved' } })
    expect(wrapper.find('button').exists()).toBe(false)
    expect(wrapper.text()).toContain('approved')
  })
})
