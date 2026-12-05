import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import { playwright } from '@vitest/browser-playwright';

const phoneTestFiles = [
  'src/components/app-core/Calendar.test.jsx',
  'src/components/app-core/FeedbackDialog.browser.jsx',
  'src/components/diary/DiaryDatePicker.test.jsx',
  'src/components/diary/DiaryMealCard.test.jsx',
  'src/pages/connections/Connections.test.jsx',
];

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  optimizeDeps:
    mode === 'phone'
      ? {
          entries: phoneTestFiles,
          include: [
            '@testing-library/react',
            '@testing-library/user-event',
            '@mui/icons-material/ChatBubbleOutlineOutlined',
          ],
        }
      : undefined,
  server: {
    host: process.env.HOST || 'localhost',
    port: 3000,
    strictPort: mode !== 'phone',
    allowedHosts: ['macromapper.localhost'],
    watch: { usePolling: process.env.CHOKIDAR_USEPOLLING === 'true' },
  },
  build: { outDir: 'dist', target: ['chrome117', 'edge121', 'firefox121', 'safari17'] },
  test: {
    include: mode === 'phone' ? phoneTestFiles : ['src/**/*.test.{js,jsx}'],
    clearMocks: true,
    environment: 'jsdom',
    css: { include: [/\.module\.css$/] },
    globals: true,
    browser: {
      enabled: mode === 'phone',
      headless: true,
      instances: [{ browser: 'chromium' }],
      provider: playwright({ contextOptions: { hasTouch: true, isMobile: true } }),
      viewport: { width: 390, height: 844 },
      commands: {
        async tapBackdrop({ iframe }, target) {
          await iframe.locator(target.selector).tap({ position: { x: 2, y: 2 } });
        },
      },
    },
    // Browser Mode registers DOM matchers itself. Only jsdom needs jest-dom.
    ...(mode !== 'phone' && { setupFiles: ['@testing-library/jest-dom/vitest'] }),
    testTimeout: 15_000,
    unstubEnvs: true,
    unstubGlobals: true,
  },
}));
