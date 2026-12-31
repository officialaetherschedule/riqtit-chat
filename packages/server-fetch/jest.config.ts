import server from '@riqtit/jest-presets/server';
import type { Config } from 'jest';

export default {
	preset: server.preset,
	testMatch: ['<rootDir>/tests/**/*.spec.(ts|js|mjs)'],
} satisfies Config;
