import type { IMessage } from '@riqtit/core-typings';

import { createAsyncTransformChain } from './transforms';

export const onClientMessageReceived = createAsyncTransformChain<IMessage>();
