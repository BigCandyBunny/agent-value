import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import SourcePopover from './SourcePopover.vue'

const REF = 'supplier:port-textil'
const FROZEN = 'Supplier Dhaka Garment Works Ltd (port-textil): BD, textiles'

describe('SourcePopover', () => {
  it('renders the ref chip with the popover closed', () => {
    const wrapper = mount(SourcePopover, { props: { refId: REF, frozen: FROZEN } })
    expect(wrapper.text()).toContain(REF)
    expect(wrapper.find('.popover').exists()).toBe(false)
  })

  it('opens on click and shows the frozen source text', async () => {
    const wrapper = mount(SourcePopover, { props: { refId: REF, frozen: FROZEN } })
    await wrapper.find('button.ref-chip').trigger('click')
    expect(wrapper.find('.popover').text()).toContain('Dhaka Garment Works')
  })

  it('verifies the ref live on first open when a resolver is provided', async () => {
    const resolver = vi
      .fn<(ref: string) => Promise<string>>()
      .mockResolvedValue('LIVE ROW TEXT')
    const wrapper = mount(SourcePopover, {
      props: { refId: REF, frozen: FROZEN, resolver },
    })
    await wrapper.find('button.ref-chip').trigger('click')
    await flushPromises()
    expect(resolver).toHaveBeenCalledWith(REF)
    expect(wrapper.find('.live').text()).toContain('LIVE ROW TEXT')
  })

  it('shows the failure loudly when the live check fails', async () => {
    const resolver = vi
      .fn<(ref: string) => Promise<string>>()
      .mockRejectedValue(new Error('unresolvable ref'))
    const wrapper = mount(SourcePopover, {
      props: { refId: REF, frozen: FROZEN, resolver },
    })
    await wrapper.find('button.ref-chip').trigger('click')
    await flushPromises()
    expect(wrapper.find('.live-error').text()).toContain('unresolvable ref')
  })
})
