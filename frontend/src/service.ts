import { defineStore } from 'pinia'
import { getHealth } from './api/health'

export const useService = defineStore('service', {
  state: () => ({ checking: false, version: '', checkedAt: '' }),
  actions: {
    async check() {
      if (this.checking) return
      this.checking = true
      try {
        this.version = (await getHealth()).version
      } catch {
        this.version = ''
      } finally {
        this.checkedAt = new Date().toLocaleTimeString('zh-CN', { hour12: false })
        this.checking = false
      }
    },
  },
})
