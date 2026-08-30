import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { Provenance } from '@/api/types'
import ProvenancePanel from './ProvenancePanel.vue'

const PROVENANCE: Provenance = {
  system_prompt: 'you are a diagnostic assistant',
  user_prompt: 'breach on P-101',
  tool_events: [
    {
      name: 'query_telemetry',
      tool_input: { asset_id: 'P-101' },
      output: 'vib_rms mean 2.8',
    },
    {
      name: 'search_manual',
      tool_input: { query: 'bearing' },
      output: '[doc_id man-p100, section 4.2] …',
    },
  ],
}

describe('ProvenancePanel', () => {
  it('is collapsed by default, summarising the tool-call count', () => {
    const wrapper = mount(ProvenancePanel, { props: { provenance: PROVENANCE } })
    expect(wrapper.text()).toContain('2 tool calls')
    expect(wrapper.text()).not.toContain('you are a diagnostic assistant')
  })

  it('expands to show prompts and every tool event', async () => {
    const wrapper = mount(ProvenancePanel, { props: { provenance: PROVENANCE } })
    await wrapper.get('button.toggle').trigger('click')
    expect(wrapper.text()).toContain('you are a diagnostic assistant')
    expect(wrapper.text()).toContain('query_telemetry')
    expect(wrapper.text()).toContain('search_manual')
    expect(wrapper.text()).toContain('vib_rms mean 2.8')
  })
})
