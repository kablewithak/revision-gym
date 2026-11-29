import type { E2EConfig } from 'e2e';

export default {
  tests: '*.e2e.ts',
  retries: 0,
  targets: [{ name: 'http', platform: 'web' }]
} satisfies E2EConfig;
