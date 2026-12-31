import { TrashRaw } from '@riqtit/models';

import { db } from './utils';

const Trash = new TrashRaw(db);
export const trashCollection = Trash.col;
