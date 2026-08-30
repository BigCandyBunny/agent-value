import './assets/main.css'

import { createApp } from 'vue'

import AppMaintenance from './AppMaintenance.vue'
import AppProcurement from './AppProcurement.vue'

// One toolchain, two demo shells: VITE_APP selects which product this dev
// server shows; VITE_API_TARGET (vite.config.ts) selects the backend.
const procurement = import.meta.env.VITE_APP === 'procurement'
document.title = procurement ? 'Procurement Negotiator' : 'Shadow Maintenance Planner'

createApp(procurement ? AppProcurement : AppMaintenance).mount('#app')
