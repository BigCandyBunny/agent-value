import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { KnowledgeEntry } from '@/api/knowledge'

import KnowledgeBrowser from './KnowledgeBrowser.vue'

const ENTRIES: KnowledgeEntry[] = [
  {
    entry_id: 'e1',
    asset_id: 'P-100',
    title: 'Cold-weather valve handling',
    summary: 'Below -15C, tap the actuator with the nylon mallet first.',
    span_refs: ['span:tr-001-s03'],
  },
  {
    entry_id: 'e2',
    asset_id: 'P-101',
    title: 'Post-greasing vibration',
    summary: 'Vibration after greasing means over-greasing; run at low load.',
    span_refs: ['span:tr-002-s02'],
  },
]

describe('KnowledgeBrowser', () => {
  it('groups entries by asset', () => {
    const wrapper = mount(KnowledgeBrowser, { props: { entries: ENTRIES } })
    const groups = wrapper.findAll('.asset-group')
    expect(groups).toHaveLength(2)
    expect(groups[0]!.text()).toContain('P-100')
    expect(groups[0]!.text()).toContain('Cold-weather valve handling')
    expect(groups[1]!.text()).toContain('P-101')
  })

  it('shows each entry with its span ref chips', () => {
    const text = mount(KnowledgeBrowser, { props: { entries: ENTRIES } }).text()
    expect(text).toContain('span:tr-001-s03')
    expect(text).toContain('nylon mallet')
  })

  it('renders an explicit empty state', () => {
    const wrapper = mount(KnowledgeBrowser, { props: { entries: [] } })
    expect(wrapper.text()).toContain('no approved knowledge yet')
  })
})
