import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// https://vitejs.dev/config/
export default defineConfig(() => ({
	base: './',
	esbuild: {},
	plugins: [react()],
	optimizeDeps: {
		include: ['@riqtit/fuselage', '@riqtit/ui-contexts', '@riqtit/message-parser', '@riqtit/core-typings'],
	},
	build: {
		commonjsOptions: {
			include: [/packages\/fuselage\//, /ui-contexts/, /core-typings/, /message-parser/, /node_modules/],
		},
	},
}));
