import { api } from '@riqtit/core-services';

import { localBroker } from './localBroker';

api.setBroker(localBroker);
void api.start();
