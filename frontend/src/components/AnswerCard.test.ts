import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { QAResponse } from '@/api/knowledge'

import AnswerCard from './AnswerCard.vue'

const ANSWERED: QAResponse = {
  kind: 'answered',
  answer: 'Tap the actuator housing twice with the nylon mallet before opening.',
  span_refs: ['span:tr-001-s03'],
  sources: [
    {
      ref: 'span:tr-001-s03',
      resolved: "Odd Gundersen, 'Pumps and winter operation' (2026-05-12), passage 3",
    },
  ],
  gap_id: null,
  calls: 2,
  total_cost_nok: '0.31',
}

const GAP: QAResponse = {
  kind: 'gap',
  answer: null,
  span_refs: [],
  sources: [],
  gap_id: 7,
  calls: 2,
  total_cost_nok: '0.12',
}

describe('AnswerCard', () => {
  it('renders an answered outcome with its source ref chips', () => {
    const wrapper = mount(AnswerCard, { props: { outcome: ANSWERED } })
    expect(wrapper.text()).toContain('nylon mallet')
    expect(wrapper.text()).toContain('span:tr-001-s03')
    expect(wrapper.find('.gap-notice').exists()).toBe(false)
  })

  it('renders a gap outcome as not captured, never an answer', () => {
    const wrapper = mount(AnswerCard, { props: { outcome: GAP } })
    const notice = wrapper.find('.gap-notice')
    expect(notice.exists()).toBe(true)
    expect(notice.text().toLowerCase()).toContain('not captured')
    expect(notice.text().toLowerCase()).toContain('interview agenda')
  })
})
