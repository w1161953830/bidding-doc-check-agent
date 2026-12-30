import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import App from '../src/App.vue'
import { getHealth } from '../src/api/health'

afterEach(() => vi.unstubAllGlobals())

describe('本机连接', () => {
  it('连接失败后可重试并显示真实版本', async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(Response.json({ status: 'ok', mode: 'local', version: '0.8.0' }))
    vi.stubGlobal('fetch', fetchMock)
    const wrapper = mount(App, { global: { plugins: [createPinia()] } })
    await flushPromises()
    expect(wrapper.text()).toContain('无法连接本地服务')
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('本地服务已连接')
    expect(wrapper.text()).toContain('0.8.0')
    expect(fetchMock).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('拒绝不符合本地模式的响应', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(Response.json({ status: 'ok', mode: 'remote', version: '1' })),
    )
    await expect(getHealth()).rejects.toThrow('响应格式错误')
  })
})
