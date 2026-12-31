import type * as UiKit from '@riqtit/ui-kit';
import type { ComponentType, ReactElement, ReactNode } from 'react';

export const createSurfaceRenderer = <S extends UiKit.SurfaceRenderer<ReactElement<any>>>(
	SurfaceComponent: ComponentType<{ children: ReactNode }>,
	surfaceRenderer: S,
) =>
	function Surface(blocks: readonly UiKit.LayoutBlock[], conditions: UiKit.Conditions = {}) {
		return (
			<SurfaceComponent>
				{surfaceRenderer.render(blocks, {
					engine: 'riqtit',
					...conditions,
				})}
			</SurfaceComponent>
		);
	};
