import { test, expect } from '@playwright/test'

for (const port of [5173, 8766]) {
  test('仅本机访问、连接与重试 ' + port, async ({ page }) => {
    const outside: string[] = []
    const origin = 'http://127.0.0.1:' + port
    let fail = false
    await page.route('**/*', async (route) => {
      const url = new URL(route.request().url())
      if (url.origin !== origin) {
        outside.push(url.origin)
        return route.abort()
      }
      if (fail && url.pathname === '/api/v1/health') return route.fulfill({ status: 503 })
      return route.continue()
    })
    await page.goto(origin)
    const heading = page.getByRole('heading')
    await expect(heading).toHaveText('本地服务已连接')
    const retry = page.getByRole('button', { name: '重新检查' })
    fail = true
    await retry.click()
    await expect(heading).toHaveText('无法连接本地服务')
    fail = false
    await retry.click()
    await expect(heading).toHaveText('本地服务已连接')
    await page.setViewportSize({ width: 375, height: 760 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
    expect(outside).toEqual([])
  })
}
