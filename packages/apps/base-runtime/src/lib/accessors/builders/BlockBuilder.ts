import { BlockBuilder as AppsEngineBlockBuilder } from '@riqtit/apps-engine/definition/uikit/blocks/BlockBuilder';

import { AppObjectRegistry } from '../../../AppObjectRegistry';

/**
 * Local BlockBuilder that extends the apps-engine BlockBuilder.
 * It overrides the constructor to source the appId from the registry
 * instead of requiring it as a constructor argument.
 *
 * @deprecated please prefer the riqtit/ui-kit components
 */
export class BlockBuilder extends AppsEngineBlockBuilder {
	constructor() {
		super(String(AppObjectRegistry.get('id') ?? ''));
	}
}
