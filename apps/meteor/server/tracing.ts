import { startTracing } from '@riqtit/tracing';

import { client } from './database/utils';

startTracing({ service: 'core', db: client });
