import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { Gap } from '@/api/knowledge'

import GapAgenda from './GapAgenda.vue'

const GAPS: Gap[] = [
  {
    gap_id: 1,
    question: 'How do I calibrate the flow meter on P-100?',
    asset_id: 'P-100',
    status: 'open',
    created_at: '2026-08-30T10:00:00Z',
  },
  {
    gap_id: 2,
    question: 'What torque for the coupling bolts?',
    asset_id: 'P-100',
    status: 'open',
    created_at: '2026-08-30T11:00:00Z',
  },
  {
    gap_id: 3,
    question: 'Why does the seal pot level drop overnight?',
    asset_id: 'P-102',
    status: 'open',
    created_at: '2026-08-30T12:00:00Z',
  },
]

describe('GapAgenda', () => {
  it('renders as a proposed interview agenda grouped by asset', () => {
    const wrapper = mount(GapAgenda, { props: { gaps: GAPS } })
    expect(wrapper.text().toLowerCase()).toContain('interview agenda')
    const groups = wrapper.findAll('.agenda-group')
    expect(groups).toHaveLength(2)
    expect(groups[0]!.text()).toContain('P-100')
    expect(groups[0]!.findAll('li')).toHaveLength(2)
    expect(groups[1]!.text()).toContain('P-102')
  })

  it('lists every open question', () => {
    const text = mount(GapAgenda, { props: { gaps: GAPS } }).text()
    expect(text).toContain('calibrate the flow meter')
    expect(text).toContain('seal pot level')
  })

  it('renders an explicit empty state', () => {
    const wrapper = mount(GapAgenda, { props: { gaps: [] } })
    expect(wrapper.text()).toContain('no open gaps')
  })
})
