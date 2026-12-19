import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import { playwright } from '@vitest/browser-playwright';

const phoneTestFiles = [
  'src/components/app-core/Calendar.test.jsx',
  'src/components/app-core/FeedbackEntry.test.jsx',
  'src/components/diary/DiaryDatePicker.test.jsx',
  'src/components/diary/DiaryMealCard.test.jsx',
  'src/components/foods/FoodTree.test.jsx',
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
            '@mui/icons-material/BookmarksOutlined',
            '@mui/icons-material/Add',
            '@mui/icons-material/ArrowBack',
            '@mui/icons-material/ArrowForward',
            '@mui/icons-material/AutoAwesome',
            '@mui/icons-material/Check',
            '@mui/icons-material/ChevronRight',
            '@mui/icons-material/DeleteOutlineOutlined',
            '@mui/icons-material/EditOutlined',
            '@mui/icons-material/LayersOutlined',
            '@mui/icons-material/LockOutlined',
            '@mui/icons-material/Public',
            '@mui/icons-material/Remove',
            '@mui/icons-material/RestaurantMenuOutlined',
            '@mui/icons-material/Search',
            '@mui/icons-material/Send',
            '@mui/icons-material/Tune',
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
