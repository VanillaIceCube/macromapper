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

const mixedEvidence = {
  source_backed_ai_components: { label: 'Official parent; AI components', color: 'success' },
  partially_source_backed: { label: 'Partially source-backed estimate', color: 'warning' },
};

function evidenceBadge(status, official) {
  if (status === 'legacy_unverified' && official) {
    return { label: 'Legacy official; evidence unrecorded', color: 'warning' };
  }
  return mixedEvidence[status];
}

export const foodEvidenceLabel = (item) =>
  evidenceBadge(item.evidence?.status, item.provenance === 'official')?.label ||
  foodProvenanceLabels[
    item.evidence?.status === 'user_modified_estimate' ? 'user_modified_estimate' : item.provenance
  ] ||
  'Unknown';

const draftSources = {
  official_verified: { label: 'Official / Verified', color: 'success' },
  catalog_estimate: { label: 'Catalog Estimate', color: 'info' },
  community_estimate: { label: foodProvenanceLabels.community_estimate, color: 'info' },
  ai_estimate: { label: foodProvenanceLabels.ai_estimate, color: 'warning' },
  user_modified_estimate: { label: 'AI Estimate — Adjusted by You', color: 'warning' },
  user_entered: { label: foodProvenanceLabels.user_entered, color: 'default' },
};

export const draftFoodSource = (item) =>
  evidenceBadge(item.evidence?.status, item.source_kind === 'official_verified') ??
  draftSources[item.source_kind] ??
  draftSources.ai_estimate;
