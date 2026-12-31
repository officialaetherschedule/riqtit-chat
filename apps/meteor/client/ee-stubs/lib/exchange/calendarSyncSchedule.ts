// Riqtit CE: no-op stub replacing Riqtit EE module "ee/lib/exchange/calendarSyncSchedule"
export const DEFAULT_INTERVAL_HOURS = 24;

export const DEFAULT_WINDOW_DAYS = 7;

export const getCalendarSyncIntervalHours = (value: number): number =>
	Number.isFinite(value) && value > 0 ? value : DEFAULT_INTERVAL_HOURS;

export const getCalendarSyncWindowDays = (value: number): number =>
	Number.isFinite(value) && value > 0 ? value : DEFAULT_WINDOW_DAYS;
