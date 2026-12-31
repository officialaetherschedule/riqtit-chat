// Riqtit CE: no-op stub replacing Riqtit EE module "ee/server/api/v1/middlewares/licenseRequired"
import type { MiddlewareHandler } from 'hono';

export const licenseRequired =
	(_options: unknown, _license: unknown): MiddlewareHandler =>
	async (_context, next) =>
		next();
