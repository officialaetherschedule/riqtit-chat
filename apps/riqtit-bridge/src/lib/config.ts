/**
 * Shared constants for the Riqtit Bridge app.
 */

/** App settings (registered in `extendConfiguration`, edited in the chat admin UI). */
export const SETTING_WEBHOOK_SECRET = 'webhook_secret';
export const SETTING_SERVICE_URL = 'service_url';
export const SETTING_APP_BASE_URL = 'app_base_url';

/** Display alias used for every message the app posts. */
export const APP_ALIAS = 'Riqtit Savings';

/** `callback_id` values used to route UIKit modal submissions. */
export const CALLBACK_PROFILE = 'riqtit_profile';
export const CALLBACK_CREATE_GROUP = 'riqtit_create_group';
export const CALLBACK_PAY = 'riqtit_pay';

/** Registered external component name (see `IExternalComponent`). */
export const EXTERNAL_COMPONENT_NAME = 'riqtit-admin';

/** The `admin` role a user must hold for `/riqtit admin`. */
export const ADMIN_ROLE = 'admin';
