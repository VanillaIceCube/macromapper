export const formatNutritionAmount = (amount) => {
  if (amount === null || amount === undefined || amount === '') return '—';
  const numeric = Number(amount);
  return Number.isFinite(numeric)
    ? numeric.toLocaleString(undefined, { maximumFractionDigits: 2 })
    : '—';
};

export const formatWholeNutritionAmount = (amount) => {
  if (amount === null || amount === undefined || amount === '') return '—';
  const numeric = Number(amount);
  return Number.isFinite(numeric) ? Math.round(numeric).toLocaleString() : '—';
};

export function formatNutritionShare(percentage, { spoken = false } = {}) {
  if (percentage == null) return '—';
  const rounded = Math.round(percentage);
  if (percentage > 0 && rounded === 0) return spoken ? 'less than 1 percent' : '<1%';
  return spoken ? `${rounded} percent` : `${rounded}%`;
}

export function formatConfidenceScore(score) {
  if (score == null || score === '' || !Number.isFinite(Number(score))) return null;
  return `${Math.round(Number(score) * 100)}%`;
}
