import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { Bid } from '@/api/procurement'
import NegotiationTree from './NegotiationTree.vue'

const BIDS: Bid[] = [
  {
    supplier_id: 'sup-qingdao',
    offered_unit_price_nok: 310,
    lead_time_days: 12,
    outreach_email: {
      subject: 'RFQ SKF-6205 x24',
      body: 'Please quote 24 units within 14 days.',
    },
    rationale: 'Lowest price by a wide margin.',
    gate_verdict: { passed: false, reasons: ["ESG status 'flagged' is not 'verified'"] },
  },
  {
    supplier_id: 'sup-nordisk',
    offered_unit_price_nok: 620,
    lead_time_days: 8,
    outreach_email: { subject: 'RFQ bearings', body: 'Quote please.' },
    rationale: 'Compliant and fast.',
    gate_verdict: { passed: true, reasons: [] },
  },
]

describe('NegotiationTree', () => {
  it('renders one thread per vendor', () => {
    const wrapper = mount(NegotiationTree, {
      props: { bids: BIDS, selectedSupplierId: 'sup-nordisk' },
    })
    expect(wrapper.findAll('.thread')).toHaveLength(2)
  })

  it('shows the drafted email marked as never sent', () => {
    const wrapper = mount(NegotiationTree, {
      props: { bids: BIDS, selectedSupplierId: 'sup-nordisk' },
    })
    const thread = wrapper.findAll('.thread')[0]!
    expect(thread.text()).toContain('RFQ SKF-6205 x24')
    expect(thread.text()).toContain('Please quote 24 units')
    expect(thread.text().toLowerCase()).toContain('draft — not sent')
  })

  it('shows per-thread provenance: rationale and gate reasons', () => {
    const wrapper = mount(NegotiationTree, {
      props: { bids: BIDS, selectedSupplierId: 'sup-nordisk' },
    })
    const failed = wrapper.findAll('.thread')[0]!
    expect(failed.text()).toContain('Lowest price by a wide margin.')
    expect(failed.text()).toContain("ESG status 'flagged'")
  })

  it('badges the selected thread', () => {
    const wrapper = mount(NegotiationTree, {
      props: { bids: BIDS, selectedSupplierId: 'sup-nordisk' },
    })
    const threads = wrapper.findAll('.thread')
    expect(threads[1]!.classes()).toContain('selected')
    expect(threads[1]!.text().toLowerCase()).toContain('selected by gate')
    expect(threads[0]!.classes()).not.toContain('selected')
  })
})
