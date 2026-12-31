import type { WithId } from 'mongodb';
import * as z from 'zod';

import { TimestampSchema } from './utils';

export const IRiqtitRecordSchema = z.object({
	_id: z.string(),
	_updatedAt: TimestampSchema,
});

export type IRiqtitRecord = z.infer<typeof IRiqtitRecordSchema>;

export type RiqtitRecordDeleted<T> = WithId<T> & {
	_updatedAt: Date;
	_deletedAt: Date;
	__collection__: string;
};
