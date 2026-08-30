import './assets/main.css'

import { createApp } from 'vue'

import AppKnowledge from './AppKnowledge.vue'
import AppMaintenance from './AppMaintenance.vue'
import AppProcurement from './AppProcurement.vue'
import AppSimulator from './AppSimulator.vue'
import AppTransparency from './AppTransparency.vue'

// One toolchain, one demo shell per app: VITE_APP selects which product this
// dev server shows; VITE_API_TARGET (vite.config.ts) selects the backend.
const shells = {
  procurement: { component: AppProcurement, title: 'Procurement Negotiator' },
  simulator: { component: AppSimulator, title: 'Strategy Simulator' },
  transparency: { component: AppTransparency, title: 'Transparency Auditor' },
  knowledge: { component: AppKnowledge, title: 'Knowledge Capture' },
  maintenance: { component: AppMaintenance, title: 'Shadow Maintenance Planner' },
} as const

const key = (import.meta.env.VITE_APP ?? 'maintenance') as keyof typeof shells
const shell = shells[key] ?? shells.maintenance
document.title = shell.title

createApp(shell.component).mount('#app')
