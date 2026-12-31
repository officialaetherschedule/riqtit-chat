/**
 * Formatting helpers. All money values are integers in pesewas
 * (1 GHS = 100 pesewas — INTEGRATION_CONTRACT §1); floats never appear.
 */

export function formatPesewas(pesewas: number | null | undefined): string {
	const value = typeof pesewas === 'number' && Number.isFinite(pesewas) ? pesewas : 0;
	return `GHS ${(value / 100).toFixed(2)}`;
}

export function formatPercentage(saved: number | null | undefined, target: number | null | undefined): string {
	const savedValue = typeof saved === 'number' && Number.isFinite(saved) ? saved : 0;
	const targetValue = typeof target === 'number' && Number.isFinite(target) ? target : 0;
	if (targetValue <= 0) {
		return '0%';
	}

	return `${Math.max(0, Math.min(100, Math.floor((savedValue / targetValue) * 100)))}%`;
}
