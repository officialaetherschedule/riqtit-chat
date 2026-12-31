import type { App } from '@riqtit/apps-engine/definition/App';
import type { IHttp } from '@riqtit/apps-engine/definition/accessors/IHttp';
import type { IModify } from '@riqtit/apps-engine/definition/accessors/IModify';
import type { IPersistence } from '@riqtit/apps-engine/definition/accessors/IPersistence';
import type { IRead } from '@riqtit/apps-engine/definition/accessors/IRead';
import { ButtonStyle } from '@riqtit/apps-engine/definition/uikit/blocks/Elements';
import type { ISlashCommand } from '@riqtit/apps-engine/definition/slashcommands/ISlashCommand';
import type { ISlashCommandPreview, ISlashCommandPreviewItem } from '@riqtit/apps-engine/definition/slashcommands/ISlashCommandPreview';
import { SlashCommandPreviewItemType } from '@riqtit/apps-engine/definition/slashcommands/ISlashCommandPreview';
import type { SlashCommandContext } from '@riqtit/apps-engine/definition/slashcommands/SlashCommandContext';

import { sectionBlock, buttonElement, markdown, contextBlock } from '../lib/blocks';
import type { Block } from '../lib/blocks';
import { ADMIN_ROLE } from '../lib/config';
import { deliverPersonalMessage, sendAppCard } from '../lib/messaging';
import {
	areSettingsConfigured,
	describeServiceError,
	fetchStatus,
	isProfileIncomplete,
	parseJsonResponse,
	readBridgeSettings,
} from '../lib/service';
import { buildStatusCard } from '../lib/statusCard';
import type { ModalView } from '../modals/common';
import { buildCreateGroupModal } from '../modals/createGroupModal';
import { buildPayModal } from '../modals/payModal';
import { buildProfileModal } from '../modals/profileModal';

/**
 * The `/riqtit` slash command (INTEGRATION_CONTRACT §10).
 *
 *   /riqtit | /riqtit status — personal status card (opens the profile modal
 *                              when the profile is incomplete)
 *   /riqtit create           — group-creation modal → POST /bridge/create-group
 *   /riqtit pay              — payment modal → POST /bridge/pay-init
 *   /riqtit admin            — Control Plane link (admins only)
 */
export class RiqtitCommand implements ISlashCommand {
	public command = 'riqtit';
	public i18nParamsExample = '[status | create | pay | admin]';
	public i18nDescription = 'Riqtit Savings Engine: view your savings status, create a savings group, make a payment, or open the admin Control Plane.';
	public providesPreview = true;

	constructor(private readonly app: App) {}

	public async executor(context: SlashCommandContext, read: IRead, modify: IModify, http: IHttp, _persis: IPersistence): Promise<void> {
		const [subcommand] = context.getArguments();
		await this.handleSubcommand((subcommand ?? 'status').toLowerCase(), context, read, modify, http);
	}

	public async previewer(_context: SlashCommandContext, _read: IRead, _modify: IModify, _http: IHttp, _persis: IPersistence): Promise<ISlashCommandPreview> {
		// Purely static — the previewer must never hit the network.
		return {
			i18nTitle: 'Riqtit Savings commands',
			items: [
				item('status', 'status — your personal savings status card'),
				item('create', 'create — create a savings group in this room'),
				item('pay', 'pay — make a payment (contribution, security deposit, goal deposit)'),
				item('admin', 'admin — Control Plane link (admins only)'),
			],
		};
	}

	public async executePreviewItem(
		item: ISlashCommandPreviewItem,
		context: SlashCommandContext,
		read: IRead,
		modify: IModify,
		http: IHttp,
		_persis: IPersistence,
	): Promise<void> {
		await this.handleSubcommand(item.id, context, read, modify, http);
	}

	private async handleSubcommand(subcommand: string, context: SlashCommandContext, read: IRead, modify: IModify, http: IHttp): Promise<void> {
		try {
			switch (subcommand) {
				case 'status':
					await this.statusAction(context, read, modify, http);
					return;
				case 'create':
					await this.createAction(context, read, modify);
					return;
				case 'pay':
					await this.payAction(context, read, modify);
					return;
				case 'admin':
					await this.adminAction(context, read, modify);
					return;
				case 'help':
				default:
					await this.helpAction(context, read, modify);
					return;
			}
		} catch (error) {
			this.app.getLogger().error(`Error while handling /riqtit ${subcommand}:`, error);
			await this.replyInRoom(
				context,
				read,
				modify,
				[sectionBlock('*Riqtit Savings:* something went wrong while talking to the savings service. Please try again.')],
			);
		}
	}

	private async statusAction(context: SlashCommandContext, read: IRead, modify: IModify, http: IHttp): Promise<void> {
		const settings = await readBridgeSettings(read);
		if (!areSettingsConfigured(settings)) {
			await this.replyNotConfigured(context, read, modify);
			return;
		}

		const user = context.getSender();
		const { response, payload } = await fetchStatus(http, settings, user.id);

		if (response.statusCode !== 200 || !payload) {
			await this.replyInRoom(
				context,
				read,
				modify,
				[sectionBlock(`*Riqtit Savings:* could not load your status. ${describeServiceError(response.statusCode, parseJsonResponse(response))}`)],
			);
			return;
		}

		if (isProfileIncomplete(payload)) {
			await this.openModal(context, read, modify, buildProfileModal(user, context.getRoom().id));
			return;
		}

		const blocks = buildStatusCard(payload);
		await deliverPersonalMessage(modify, read, user, blocks, 'Your Riqtit Savings status', context.getRoom());
	}

	private async createAction(context: SlashCommandContext, read: IRead, modify: IModify): Promise<void> {
		await this.openModal(context, read, modify, buildCreateGroupModal(context.getRoom().id));
	}

	private async payAction(context: SlashCommandContext, read: IRead, modify: IModify): Promise<void> {
		await this.openModal(context, read, modify, buildPayModal(context.getRoom().id));
	}

	private async adminAction(context: SlashCommandContext, read: IRead, modify: IModify): Promise<void> {
		// Re-read the sender so the role list is fresh, then check for `admin`.
		const sender = context.getSender();
		const freshUser = await read.getUserReader().getById(sender.id);
		const roles = freshUser?.roles ?? sender.roles ?? [];

		if (!roles.includes(ADMIN_ROLE)) {
			await this.replyInRoom(
				context,
				read,
				modify,
				[sectionBlock('*Riqtit Savings:* the Control Plane is restricted to workspace administrators.')],
			);
			return;
		}

		const settings = await readBridgeSettings(read);
		const base = settings.appBaseUrl || settings.serviceUrl;
		if (!base) {
			await this.replyNotConfigured(context, read, modify);
			return;
		}

		const url = `${base}/admin`;
		const blocks: Array<Block> = [
			sectionBlock('*Riqtit Savings — Admin Control Plane*'),
			sectionBlock('Open the dashboard to review escrow, payouts, groups, KYC and audit:', {
				accessory: buttonElement('admin_open', 'Open Control Plane', { url, style: ButtonStyle.PRIMARY }),
			}),
			contextBlock([markdown(`<${url}|${url}>`)]),
		];

		await this.replyInRoom(context, read, modify, blocks);
	}

	private async helpAction(context: SlashCommandContext, read: IRead, modify: IModify): Promise<void> {
		const blocks: Array<Block> = [
			sectionBlock(
				[
					'*Riqtit Savings* — commands',
					'• `/riqtit` or `/riqtit status` — your personal savings status card',
					'• `/riqtit create` — create a savings group in this room',
					'• `/riqtit pay` — make a payment (contribution, security deposit, goal deposit)',
					'• `/riqtit admin` — Control Plane link (admins only)',
				].join('\n'),
			),
		];

		await this.replyInRoom(context, read, modify, blocks);
	}

	private async openModal(context: SlashCommandContext, read: IRead, modify: IModify, view: ModalView): Promise<void> {
		const triggerId = context.getTriggerId();
		if (!triggerId) {
			await this.replyInRoom(context, read, modify, [
				sectionBlock('*Riqtit Savings:* this view can only be opened from a regular message box — type the command and press enter.'),
			]);
			return;
		}

		await modify.getUiController().openSurfaceView(view, { triggerId }, context.getSender());
	}

	private async replyInRoom(context: SlashCommandContext, read: IRead, modify: IModify, blocks: Array<Block>): Promise<void> {
		const room = context.getRoom();
		const text = 'Riqtit Savings';
		await sendAppCard(modify, read, room, blocks, text);
	}

	private async replyNotConfigured(context: SlashCommandContext, read: IRead, modify: IModify): Promise<void> {
		await this.replyInRoom(context, read, modify, [
			sectionBlock('*Riqtit Savings:* the app is missing its Service URL or Webhook Secret setting — ask an administrator to configure it in the app settings.'),
		]);
	}
}

function item(id: string, value: string): ISlashCommandPreviewItem {
	return { id, type: SlashCommandPreviewItemType.TEXT, value };
}
