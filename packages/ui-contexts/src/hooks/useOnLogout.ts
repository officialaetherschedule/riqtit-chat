import type { OffCallbackHandler } from '@riqtit/emitter';
import { useContext } from 'react';

import { UserContext } from '../UserContext';

export const useOnLogout = (): ((callback: () => void) => OffCallbackHandler) => useContext(UserContext).onLogout;
