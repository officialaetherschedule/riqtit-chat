import 'express';

import type { IUser } from '@riqtit/core-typings';

declare module 'express' {
	interface Request {
		userId?: string;
		user?: IUser;
		unauthorized?: boolean;
	}
}
declare global {
	namespace Express {
		// oxlint-disable-next-line @typescript-eslint/no-empty-interface -- merges with Passport's Express.User
		interface User extends IUser {}
	}
}
