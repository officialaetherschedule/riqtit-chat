import { FieldLabel as FieldLabelComponent } from '@riqtit/fuselage';
import { useMergedRefs } from '@riqtit/fuselage-hooks';
import type { ComponentProps } from 'react';

import { useFieldLabel } from '../FieldContext';

export type ReferencedLabelProps = ComponentProps<typeof FieldLabelComponent>;

const ReferencedLabel = ({ children, ref, ...props }: ReferencedLabelProps) => {
	const [labelRef, id] = useFieldLabel();
	const mergedRef = useMergedRefs(ref, labelRef);

	return (
		<FieldLabelComponent {...props} ref={mergedRef} htmlFor={id}>
			{children}
		</FieldLabelComponent>
	);
};

export default ReferencedLabel;
