import type { SelectOption } from '@riqtit/fuselage';

export type CustomFieldMetadata = {
	name: string;
	label?: string;
	type: 'select' | 'text';
	required?: boolean;
	defaultValue?: any;
	minLength?: number;
	maxLength?: number;
	options?: SelectOption[];
};
