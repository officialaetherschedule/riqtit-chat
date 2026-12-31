import '@riqtit/ui-contexts';

declare module '@riqtit/ui-contexts' {
	interface IRouterPaths {
		'setup-wizard': {
			pathname: `/setup-wizard${`/${string}` | ''}`;
			pattern: '/setup-wizard/:step?';
		};
	}
}
