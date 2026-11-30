import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  use: {
    baseURL: process.env.LEADRADAR_E2E_BASE_URL ?? 'http://127.0.0.1:8080',
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH,
      args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
    },
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'iphone-layout', use: { ...devices['iPhone 13'], defaultBrowserType: 'chromium' } },
    ...(process.env.LEADRADAR_WEBKIT ? [{
      name: 'iphone-webkit', use: { ...devices['iPhone 13'], browserName: 'webkit' as const, launchOptions: {} },
    }] : []),
  ],
})
