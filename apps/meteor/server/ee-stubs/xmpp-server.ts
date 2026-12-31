// Riqtit CE: no-op stub replacing Rocket.Chat EE module "@rocket.chat/xmpp-server"
export const XMPP_SERVER_DEFAULTS = {
	port: 5222,
	mucSubdomain: 'conference',
} as const;

export function normalizeDomain(domain: string): string {
	const normalized = domain
		.trim()
		.replace(/^https?:\/\//, '')
		.replace(/\/.*$/, '')
		.toLowerCase();

	if (!normalized || !/^[a-z0-9.-]+$/.test(normalized) || !normalized.includes('.')) {
		throw new Error('Invalid XMPP server domain');
	}

	return normalized;
}
