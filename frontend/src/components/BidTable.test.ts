import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { Bid } from '@/api/procurement'
import BidTable from './BidTable.vue'

const BIDS: Bid[] = [
  {
    supplier_id: 'sup-qingdao',
    offered_unit_price_nok: 310,
    lead_time_days: 12,
    outreach_email: { subject: 's', body: 'b' },
    rationale: 'cheapest',
    gate_verdict: { passed: false, reasons: ["ESG status 'flagged' is not 'verified'"] },
  },
  {
    supplier_id: 'sup-nordisk',
    offered_unit_price_nok: 620,
    lead_time_days: 8,
    outreach_email: { subject: 's', body: 'b' },
    rationale: 'solid',
    gate_verdict: { passed: true, reasons: [] },
  },
]

describe('BidTable', () => {
  it('renders one row per bid with price and lead time', () => {
    const wrapper = mount(BidTable, {
      props: { bids: BIDS, selectedSupplierId: 'sup-nordisk' },
    })
    const rows = wrapper.findAll('tbody tr')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('310')
    expect(rows[1]!.text()).toContain('8 d')
  })

  it('shows gate verdicts with distinct pass/fail classes', () => {
    const wrapper = mount(BidTable, {
      props: { bids: BIDS, selectedSupplierId: 'sup-nordisk' },
    })
    expect(wrapper.find('.verdict-failed').exists()).toBe(true)
    expect(wrapper.find('.verdict-passed').exists()).toBe(true)
  })

  it('marks the code-selected winner, not the first row', () => {
    const wrapper = mount(BidTable, {
      props: { bids: BIDS, selectedSupplierId: 'sup-nordisk' },
    })
    const rows = wrapper.findAll('tbody tr')
    expect(rows[1]!.classes()).toContain('selected')
    expect(rows[0]!.classes()).not.toContain('selected')
  })

  it('renders an explicit notice when no bid passed', () => {
    const wrapper = mount(BidTable, {
      props: { bids: [BIDS[0]!], selectedSupplierId: null },
    })
    expect(wrapper.text()).toContain('no bid passed the gate')
  })
})
