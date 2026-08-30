import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { StatementSection } from '@/api/transparency'

import StatementSectionCard from './StatementSectionCard.vue'

function section(status: StatementSection['status']): StatementSection {
  return {
    draft_id: 'd1',
    section: 'organisation',
    status,
    title: 'Organisasjon og leverandørkjede',
    claims: [
      {
        text: 'The portfolio spans tier-1 and tier-2 suppliers.',
        source_refs: ['supplier:port-jylland'],
        sources: [
          {
            ref: 'supplier:port-jylland',
            resolved: 'Supplier Jysk Komponentfabrik A/S (port-jylland): DK',
          },
        ],
      },
    ],
    created_at: '2026-08-30T12:00:00Z',
  }
}

describe('StatementSectionCard', () => {
  it('watermarks an unsigned section DRAFT', () => {
    const wrapper = mount(StatementSectionCard, {
      props: { section: section('pending') },
    })
    expect(wrapper.find('.watermark').exists()).toBe(true)
    expect(wrapper.find('.watermark').text()).toBe('DRAFT')
  })

  it('drops the watermark once the section is approved', () => {
    const wrapper = mount(StatementSectionCard, {
      props: { section: section('approved') },
    })
    expect(wrapper.find('.watermark').exists()).toBe(false)
  })

  it('renders every claim with its source ref chips', () => {
    const text = mount(StatementSectionCard, {
      props: { section: section('pending') },
    }).text()
    expect(text).toContain('tier-1 and tier-2 suppliers')
    expect(text).toContain('supplier:port-jylland')
  })

  it('emits decide with the section draft id on approval', async () => {
    const wrapper = mount(StatementSectionCard, {
      props: { section: section('pending') },
    })
    await wrapper.find('button.approve').trigger('click')
    expect(wrapper.emitted('decide')).toEqual([['d1', 'approved']])
  })
})
