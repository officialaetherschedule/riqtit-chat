import type { ITextObject } from '@riqtit/apps-engine/definition/uikit/blocks/Objects';

import { contextBlock, dividerBlock, markdown, sectionBlock } from './blocks';
import type { Block } from './blocks';
import { formatPesewas, formatPercentage } from './format';
import type { BridgeStatusResponse } from './service';

/**
 * Builds the personal status card (compact block-kit card listing the user's
 * groups with state and next payout, and their savings goals with progress).
 */
export function buildStatusCard(status: BridgeStatusResponse): Array<Block> {
	const blocks: Array<Block> = [];

	blocks.push(sectionBlock('*Your Riqtit Savings*'));

	const profile = status.profile;
	if (profile) {
		const profileBits: Array<ITextObject> = [];
		if (typeof profile.trust_score === 'number') {
			profileBits.push(markdown(`Trust score: ${profile.trust_score}`));
		}

		profileBits.push(markdown(profile.wallet_frozen ? 'Wallet: frozen' : 'Wallet: active'));
		blocks.push(contextBlock(profileBits));
	}

	blocks.push(dividerBlock());

	const groups = status.groups ?? [];
	blocks.push(sectionBlock('*Savings groups*'));
	if (groups.length === 0) {
		blocks.push(contextBlock([markdown('No groups yet — run /riqtit create in a room to start one.')]));
	}

	for (const group of groups) {
		const lines: Array<string> = [`*${group.name}* — ${group.state}`];
		const details: Array<string> = [];

		if (group.slot_number != null) {
			const slot = `Slot ${group.slot_number}${group.target_members ? ` of ${group.target_members}` : ''}`;
			// Slot S is paid in cycle S (contract §8) — that is the member's next payout.
			const payout = `next payout at cycle ${group.slot_number}${group.current_cycle != null ? ` (now cycle ${group.current_cycle})` : ''}`;
			details.push(`${slot} · ${payout}`);
		}

		if (group.contribution_amount_pesewas != null) {
			details.push(`contribution ${formatPesewas(group.contribution_amount_pesewas)}`);
		}

		if (group.deposit_balance_pesewas != null) {
			details.push(`deposit balance ${formatPesewas(group.deposit_balance_pesewas)}`);
		}

		if (details.length > 0) {
			lines.push(details.join(' · '));
		}

		blocks.push(sectionBlock(lines.join('\n')));
	}

	blocks.push(dividerBlock());

	const goals = status.goals ?? [];
	blocks.push(sectionBlock('*Savings goals*'));
	if (goals.length === 0) {
		blocks.push(contextBlock([markdown('No goals yet — create one from the savings web app, then deposit with /riqtit pay.')]));
	}

	for (const goal of goals) {
		const progress = `${formatPesewas(goal.saved_pesewas)} saved of ${formatPesewas(goal.target_pesewas)} (${formatPercentage(goal.saved_pesewas, goal.target_pesewas)})`;
		blocks.push(sectionBlock(`*${goal.name}* — ${goal.state}\n${progress}`));
	}

	return blocks;
}
