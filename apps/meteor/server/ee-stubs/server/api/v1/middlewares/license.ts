// Riqtit CE: no-op stub replacing Rocket.Chat EE module "ee/server/api/v1/middlewares/license"
import type { MiddlewareHandler } from 'hono';

export const license =
	(_options: unknown, _license: unknown): MiddlewareHandler =>
	async (_context, next) =>
		next();
