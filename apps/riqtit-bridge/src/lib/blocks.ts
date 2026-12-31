import { BlockType } from '@riqtit/apps-engine/definition/uikit/blocks/Blocks';
import type {
	IBlock,
	IContextBlock,
	IDividerBlock,
	IInputBlock,
	ISectionBlock,
} from '@riqtit/apps-engine/definition/uikit/blocks/Blocks';
import { BlockElementType, ButtonStyle } from '@riqtit/apps-engine/definition/uikit/blocks/Elements';
import type {
	AccessoryElements,
	IButtonElement,
	IInputElement,
	IPlainTextInputElement,
	IStaticSelectElement,
} from '@riqtit/apps-engine/definition/uikit/blocks/Elements';
import { TextObjectType } from '@riqtit/apps-engine/definition/uikit/blocks/Objects';
import type { IOptionObject, ITextObject } from '@riqtit/apps-engine/definition/uikit/blocks/Objects';

/**
 * Small helpers that build block-kit objects as plain literals.
 *
 * NOTE: the (deprecated but current) `BlockBuilder` class is intentionally NOT
 * used at runtime: it lives in a module that requires the external `uuid`
 * package, and block ids must be stable here anyway so that modal state and
 * field-level errors can be addressed deterministically.
 */

export function plainText(text: string): ITextObject {
	return { type: TextObjectType.PLAINTEXT, text };
}

export function markdown(text: string): ITextObject {
	return { type: TextObjectType.MARKDOWN, text };
}

export function sectionBlock(text: string, options: { blockId?: string; accessory?: AccessoryElements } = {}): ISectionBlock {
	return {
		type: BlockType.SECTION,
		...(options.blockId ? { blockId: options.blockId } : {}),
		...(options.accessory ? { accessory: options.accessory } : {}),
		text: markdown(text),
	};
}

export function contextBlock(elements: Array<ITextObject>, blockId?: string): IContextBlock {
	return {
		type: BlockType.CONTEXT,
		...(blockId ? { blockId } : {}),
		elements,
	};
}

export function dividerBlock(): IDividerBlock {
	return { type: BlockType.DIVIDER };
}

export function buttonElement(actionId: string, text: string, options: { url?: string; style?: ButtonStyle; value?: string } = {}): IButtonElement {
	return {
		type: BlockElementType.BUTTON,
		actionId,
		text: plainText(text),
		...(options.url ? { url: options.url } : {}),
		...(options.style ? { style: options.style } : {}),
		...(options.value ? { value: options.value } : {}),
	};
}

export function plainTextInput(actionId: string, placeholder: string, options: { initialValue?: string; multiline?: boolean } = {}): IPlainTextInputElement {
	return {
		type: BlockElementType.PLAIN_TEXT_INPUT,
		actionId,
		placeholder: plainText(placeholder),
		...(options.initialValue ? { initialValue: options.initialValue } : {}),
		...(options.multiline !== undefined ? { multiline: options.multiline } : {}),
	};
}

export function staticSelect(actionId: string, placeholder: string, options: Array<{ label: string; value: string }>, initialValue?: string): IStaticSelectElement {
	return {
		type: BlockElementType.STATIC_SELECT,
		actionId,
		placeholder: plainText(placeholder),
		options: options.map((option): IOptionObject => ({ text: plainText(option.label), value: option.value })),
		...(initialValue ? { initialValue } : {}),
	};
}

export function inputBlock(blockId: string, label: string, element: IInputElement, optional = false): IInputBlock {
	return {
		type: BlockType.INPUT,
		blockId,
		label: plainText(label),
		element,
		optional,
	};
}

/** Renders a `*label*` + value two-column style key/value row as a context block. */
export function fieldRow(label: string, value: string): IContextBlock {
	return contextBlock([markdown(`*${label}*`), markdown(value)]);
}

export type Block = IBlock;
