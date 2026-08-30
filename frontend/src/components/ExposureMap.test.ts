import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { SupplierRisk } from '@/api/transparency'

import ExposureMap from './ExposureMap.vue'

const RANKING: SupplierRisk[] = [
  {
    supplier_id: 'port-weld',
    name: 'Wisła Steelworks Sp. z o.o.',
    score: 2,
    signals: [
      {
        code: 'stale-or-missing-audit',
        reason: 'Wisła Steelworks was last audited: 2024-03-20.',
        weight: 2,
        source_refs: ['supplier:port-weld'],
      },
    ],
  },
  {
    supplier_id: 'port-textil',
    name: 'Dhaka Garment Works Ltd',
    score: 7,
    signals: [
      {
        code: 'high-risk-geography',
        reason: 'Dhaka Garment Works operates in textiles in BD.',
        weight: 3,
        source_refs: ['supplier:port-textil'],
      },
      {
        code: 'uncertified-high-risk-sector',
        reason: 'Dhaka Garment Works has no recognised social certification.',
        weight: 2,
        source_refs: ['supplier:port-textil'],
      },
    ],
  },
]

describe('ExposureMap', () => {
  it('renders one row per supplier, highest score first', () => {
    const wrapper = mount(ExposureMap, { props: { ranking: RANKING } })
    const rows = wrapper.findAll('.exposure-row')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('Dhaka Garment Works')
    expect(rows[1]!.text()).toContain('Wisła Steelworks')
  })

  it('shows the score and every signal reason with its refs', () => {
    const text = mount(ExposureMap, { props: { ranking: RANKING } }).text()
    expect(text).toContain('7')
    expect(text).toContain('no recognised social certification')
    expect(text).toContain('supplier:port-weld')
  })

  it('renders an explicit empty notice when nothing is flagged', () => {
    const wrapper = mount(ExposureMap, { props: { ranking: [] } })
    expect(wrapper.text()).toContain('no risk signals')
  })
})
