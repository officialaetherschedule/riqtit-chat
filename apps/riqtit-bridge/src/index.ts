import { App } from '@riqtit/apps-engine/definition/App';
import type { IAppAccessors } from '@riqtit/apps-engine/definition/accessors/IAppAccessors';
import type { IConfigurationExtend } from '@riqtit/apps-engine/definition/accessors/IConfigurationExtend';
import type { IConfigurationModify } from '@riqtit/apps-engine/definition/accessors/IConfigurationModify';
import type { IEnvironmentRead } from '@riqtit/apps-engine/definition/accessors/IEnvironmentRead';
import type { IHttp } from '@riqtit/apps-engine/definition/accessors/IHttp';
import type { ILogger } from '@riqtit/apps-engine/definition/accessors/ILogger';
import type { IModify } from '@riqtit/apps-engine/definition/accessors/IModify';
import type { IPersistence } from '@riqtit/apps-engine/definition/accessors/IPersistence';
import type { IRead } from '@riqtit/apps-engine/definition/accessors/IRead';
import type { IExternalComponent } from '@riqtit/apps-engine/definition/externalComponent/IExternalComponent';
import { ExternalComponentLocation } from '@riqtit/apps-engine/definition/externalComponent/IExternalComponent';
import type { IAppInfo } from '@riqtit/apps-engine/definition/metadata/IAppInfo';
import type { ISetting } from '@riqtit/apps-engine/definition/settings/ISetting';
import { SettingType } from '@riqtit/apps-engine/definition/settings/SettingType';
import type { IUIKitInteractionHandler } from '@riqtit/apps-engine/definition/uikit/IUIKitActionHandler';
import type { IUIKitResponse } from '@riqtit/apps-engine/definition/uikit/IUIKitInteractionType';
import type {
	UIKitViewCloseInteractionContext,
	UIKitViewSubmitInteractionContext,
} from '@riqtit/apps-engine/definition/uikit/UIKitInteractionContext';

import { createReceiptsApi } from './api/ReceiptsApi';
import { APP_ICON_DATA_URI } from './lib/branding';
import { EXTERNAL_COMPONENT_NAME, SETTING_APP_BASE_URL, SETTING_SERVICE_URL, SETTING_WEBHOOK_SECRET } from './lib/config';
import { RiqtitCommand } from './commands/RiqtitCommand';
import { handleViewSubmit } from './modals/handlers';

/**
 * RiqtitBridgeApp — bridges the Riqtit chat platform to the Riqtit Savings
 * Engine (INTEGRATION_CONTRACT §10):
 *
 *  - settings: Webhook Secret, Savings Service URL, Savings Web App Base URL
 *  - slash command `/riqtit` (status / create / pay / admin)
 *  - UIKit modals: profile completion, group creation, payment
 *  - public app API `receipts` for HMAC-signed receipt cards (§4.2)
 *  - external component "riqtit-admin" pointing at the Control Plane
 */
export class RiqtitBridgeApp extends App implements IUIKitInteractionHandler {
	constructor(info: IAppInfo, logger: ILogger, accessors?: IAppAccessors) {
		super(info, logger, accessors);
	}

	protected async extendConfiguration(configuration: IConfigurationExtend, environmentRead: IEnvironmentRead): Promise<void> {
		for (const setting of RiqtitBridgeApp.settings()) {
			await configuration.settings.provideSetting(setting);
		}

		await configuration.slashCommands.provideSlashCommand(new RiqtitCommand(this));

		await configuration.api.provideApi(createReceiptsApi(this));

		await this.registerAdminExternalComponent(configuration, environmentRead);
	}

	private static settings(): Array<ISetting> {
		return [
			{
				id: SETTING_WEBHOOK_SECRET,
				type: SettingType.PASSWORD,
				packageValue: '',
				value: '',
				required: true,
				public: false,
				i18nLabel: 'Webhook Secret',
				i18nDescription:
					'Shared HMAC-SHA256 secret for machine traffic with the Riqtit Savings Engine (integration contract §4). Must be identical to the bridge_webhook_secret setting configured in the savings service Admin Control Plane.',
			},
			{
				id: SETTING_SERVICE_URL,
				type: SettingType.STRING,
				packageValue: '',
				value: '',
				required: true,
				public: false,
				i18nLabel: 'Savings Service URL',
				i18nDescription: 'Base URL of the Riqtit Savings Engine service (FastAPI), without a trailing slash. Example: http://localhost:8000',
				i18nPlaceholder: 'http://localhost:8000',
			},
			{
				id: SETTING_APP_BASE_URL,
				type: SettingType.STRING,
				packageValue: '',
				value: '',
				required: false,
				public: false,
				i18nLabel: 'Savings Web App Base URL',
				i18nDescription:
					'Public URL of the savings web UI (Control Plane, payment pages), without a trailing slash. Used for links and the Riqtit Admin sidebar entry. Falls back to the Savings Service URL when empty.',
				i18nPlaceholder: 'https://savings.example.com',
			},
		];
	}

	/**
	 * Registers the "Riqtit Admin" external component pointing at the
	 * savings Control Plane (`{app_base_url}/admin`, falling back to the
	 * service URL).
	 *
	 * NOTE: the definition's external component has no role/permission
	 * restriction field, so it cannot be limited to admins here. Non-admins
	 * who open it simply hit the service's own admin gate (session cookie +
	 * admin role) — acceptable by design.
	 *
	 * NOTE: the URL is captured when the app initializes; Apps-Engine offers
	 * no accessor to re-register an external component later. After changing
	 * the base URL settings, disable and re-enable the app (or restart the
	 * server) so the component picks up the new URL — `onSettingUpdated`
	 * below reminds the administrator in the app log.
	 */
	private async registerAdminExternalComponent(configuration: IConfigurationExtend, environmentRead: IEnvironmentRead): Promise<void> {
		const settingsReader = environmentRead.getSettings();
		const [appBaseUrl, serviceUrl] = await Promise.all([
			settingsReader.getValueById(SETTING_APP_BASE_URL),
			settingsReader.getValueById(SETTING_SERVICE_URL),
		]);

		const base = String(appBaseUrl ?? '')
			.trim()
			.replace(/\/+$/, '') || String(serviceUrl ?? '')
			.trim()
			.replace(/\/+$/, '');

		if (!base) {
			this.getLogger().warn(
				'Riqtit Bridge: no Savings Web App Base URL (or Service URL) is configured yet — the Riqtit Admin external component was not registered. It will be registered the next time the app initializes with the setting filled in.',
			);
			return;
		}

		const component: IExternalComponent = {
			appId: this.getID(),
			name: EXTERNAL_COMPONENT_NAME,
			description: 'Riqtit Savings — Admin Control Plane (dashboard, payouts, groups, KYC, audit).',
			icon: APP_ICON_DATA_URI,
			location: ExternalComponentLocation.CONTEXTUAL_BAR,
			url: `${base}/admin`,
		};

		await configuration.externalComponents.register(component);
	}

	public async onSettingUpdated(
		setting: ISetting,
		_configurationModify: IConfigurationModify,
		_read: IRead,
		_http: IHttp,
	): Promise<void> {
		if (setting.id === SETTING_APP_BASE_URL || setting.id === SETTING_SERVICE_URL) {
			this.getLogger().warn(
				'Riqtit Bridge: the Riqtit Admin external component URL is captured at initialization. Disable and re-enable the app (or restart the server) so it picks up the new URL.',
			);
		}
	}

	public async executeViewSubmitHandler(
		context: UIKitViewSubmitInteractionContext,
		read: IRead,
		http: IHttp,
		_persistence: IPersistence,
		modify: IModify,
	): Promise<IUIKitResponse> {
		try {
			return await handleViewSubmit(context, read, http, modify);
		} catch (error) {
			this.getLogger().error('Riqtit Bridge: error while handling a modal submission:', error);
			return context.getInteractionResponder().successResponse();
		}
	}

	public async executeViewClosedHandler(
		_context: UIKitViewCloseInteractionContext,
		_read: IRead,
		_http: IHttp,
		_persistence: IPersistence,
		_modify: IModify,
	): Promise<IUIKitResponse> {
		// Modals carry no long-lived state (the room id is re-supplied on the
		// next submission), so closing needs no cleanup.
		return { success: true };
	}
}
