import {
  NUTRIENT_FIELDS as nutrientDefinitions,
  MACRO_CALORIE_FIELDS as macroDefinitions,
  macroCalorieSegments as calculateMacroCalorieSegments,
} from '../../domain/nutrition';

const nutrientPresentation = {
  calories: {
    label: 'Calories',
    note: 'Total energy',
    color: 'var(--calorie-color)',
    background: 'var(--surface-background)',
  },
  protein: {
    label: 'Protein',
    color: 'var(--protein-color)',
    background: 'var(--atlas-forest-soft)',
  },
  carbohydrates: {
    label: 'Carbs',
    color: 'var(--carbohydrate-color)',
    background: 'var(--atlas-mineral-soft)',
  },
  fat: {
    label: 'Fat',
    color: 'var(--fat-color)',
    background: 'var(--atlas-persimmon-soft)',
  },
  fiber: {
    label: 'Fiber',
    color: 'var(--fiber-color)',
    background: 'var(--surface-background)',
  },
  sugar: {
    label: 'Sugar',
    color: 'var(--sugar-color)',
    background: 'var(--surface-background)',
  },
  sodium: {
    label: 'Sodium',
    color: 'var(--sodium-color)',
    background: 'var(--surface-background)',
  },
  cholesterol: {
    label: 'Cholesterol',
    color: 'var(--cholesterol-color)',
    background: 'var(--surface-background)',
  },
};

export const NUTRIENT_FIELDS = nutrientDefinitions.map((field) => ({
  ...field,
  ...nutrientPresentation[field.key],
  ...(field.caloriesPerGram && { note: `${field.caloriesPerGram} kcal per gram` }),
}));

export const PRIMARY_NUTRIENT_FIELDS = NUTRIENT_FIELDS.filter((field) => field.primary);

// Draft rows show the editable portion. Saved rows already contain the amount eaten.
export const foodPortionCalories = (food) => (food.portionValues ?? food).calories;

export const MACRO_CALORIE_FIELDS = macroDefinitions.map(({ key, caloriesPerGram }) => ({
  key,
  caloriesPerGram,
  label: nutrientPresentation[key].label.toLowerCase(),
  displayLabel: nutrientPresentation[key].label,
  color: nutrientPresentation[key].color,
}));

export const macroCalorieSegments = (values) =>
  calculateMacroCalorieSegments(values).map((segment) => ({
    ...MACRO_CALORIE_FIELDS.find((field) => field.key === segment.key),
    ...segment,
  }));

export const foodProvenanceLabels = {
  official: 'Official',
  community_estimate: 'Community Estimate',
  ai_estimate: 'AI Estimate',
  user_modified_estimate: 'User Adjusted',
  user_entered: 'User Entered',
};

const mixedEvidenceLabels = {
  source_backed_ai_components: 'Official parent; AI components',
  partially_source_backed: 'Partially source-backed estimate',
};

function evidenceLabel(status, official) {
  if (status === 'legacy_unverified' && official) return 'Legacy official; evidence unrecorded';
  return mixedEvidenceLabels[status];
}

export const foodEvidenceLabel = (item) =>
  evidenceLabel(item.evidence?.status, item.provenance === 'official') ||
  foodProvenanceLabels[
    item.evidence?.status === 'user_modified_estimate' ? 'user_modified_estimate' : item.provenance
  ] ||
  'Unknown';

const draftSourceLabels = {
  official_verified: 'Official / Verified',
  catalog_estimate: 'Catalog Estimate',
  community_estimate: foodProvenanceLabels.community_estimate,
  ai_estimate: foodProvenanceLabels.ai_estimate,
  user_modified_estimate: 'AI Estimate — Adjusted by You',
  user_entered: foodProvenanceLabels.user_entered,
};

export const draftFoodSourceLabel = (item) =>
  evidenceLabel(item.evidence?.status, item.source_kind === 'official_verified') ??
  draftSourceLabels[item.source_kind] ??
  foodEvidenceLabel(item);

export function mealProvenanceLabel(estimateSource) {
  if (estimateSource === undefined) return 'Not recorded';
  if (estimateSource === null) return 'Direct entry';
  if (estimateSource.generator === 'openai') return draftSourceLabels.ai_estimate;
  if (estimateSource.generator === 'catalog') return draftSourceLabels.catalog_estimate;
  return 'Meal estimate';
}
