import type { Path } from '@riqtit/rest-typings';

export const APP_URL = 'https://github.com/officialaetherschedule/riqtit-chat/raw/master/dist/appsriqtittester_0.3.0.zip?raw=true';
export const APP_NAME = 'Apps.Riqtit.Tester';

type PathWithoutPrefix<TPath> = TPath extends `/apps${infer U}` ? U : never;

export function apps(path?: ''): `/api/apps`;
export function apps<TPath extends PathWithoutPrefix<Path>>(path: TPath): `/api/apps${TPath}`;
export function apps(path = '') {
	return `/api/apps${path}` as const;
}

export function installedApps() {
	return `/api/apps/installed` as const;
}
