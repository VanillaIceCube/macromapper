import * as nutrition from '../../domain/nutrition';

const nutrientPresentation = {
  calories: { label: 'Calories', color: 'var(--calorie-color)' },
  protein: { label: 'Protein', color: 'var(--protein-color)' },
  carbohydrates: { label: 'Carbs', color: 'var(--carbohydrate-color)' },
  fat: { label: 'Fat', color: 'var(--fat-color)' },
  fiber: { label: 'Fiber' },
  sugar: { label: 'Sugar' },
  sodium: { label: 'Sodium' },
  cholesterol: { label: 'Cholesterol' },
};

const withPresentation = (field) => ({ ...field, ...nutrientPresentation[field.key] });

export const NUTRIENT_FIELDS = nutrition.NUTRIENT_FIELDS.map(withPresentation);
export const PRIMARY_NUTRIENT_FIELDS = nutrition.PRIMARY_NUTRIENT_FIELDS.map(withPresentation);
export const MACRO_CALORIE_FIELDS = nutrition.MACRO_CALORIE_FIELDS.map(withPresentation);
export const macroCalorieSegments = (values) =>
  nutrition.macroCalorieSegments(values).map(withPresentation);

export const foodProvenanceLabels = {
  official: 'Official',
  community_estimate: 'Community Estimate',
  ai_estimate: 'AI Estimate',
  user_modified_estimate: 'User Adjusted',
  user_entered: 'User Entered',
};

const mixedEvidenceLabels = {
  source_backed_ai_ingredients: 'Official parent; AI ingredients',
  partially_source_backed: 'Partially source-backed estimate',
};

function evidenceLabel({
  nutrient_provenance: evidence,
  holistic_provenance: provenance,
  source_kind,
}) {
  const status = evidence?.status;
  if (provenance === 'ai_estimate') {
    if (status === 'official_verified') return 'AI Estimate · Verified nutrients';
    if (status === 'source_backed_ai_ingredients') return 'AI Estimate · Verified totals';
    if (status === 'partially_source_backed') return 'AI Estimate · Partially verified';
  }
  const official = provenance === 'official' || source_kind === 'official_verified';
  if (status === 'unverified' && official) return 'Official source · Unverified nutrients';
  if (status === 'legacy_unverified' && official) return 'Legacy official; evidence unrecorded';
  return mixedEvidenceLabels[status];
}

export const foodEvidenceLabel = (item) =>
  evidenceLabel(item) ||
  foodProvenanceLabels[
    item.nutrient_provenance?.status === 'user_modified_estimate'
      ? 'user_modified_estimate'
      : item.holistic_provenance
  ] ||
  'Unknown';

const draftSourceLabels = {
  official_verified: 'Official / Verified',
  catalog_estimate: 'Catalog Estimate',
  community_estimate: foodProvenanceLabels.community_estimate,
  ai_estimate: foodProvenanceLabels.ai_estimate,
  user_modified_estimate: 'AI Estimate - Adjusted by You',
  user_entered: foodProvenanceLabels.user_entered,
};

export const draftFoodSourceLabel = (item) =>
  evidenceLabel(item) ?? draftSourceLabels[item.source_kind] ?? foodEvidenceLabel(item);

export function mealProvenanceLabel(estimateSource) {
  if (estimateSource === undefined) return 'Not recorded';
  if (estimateSource === null) return 'Direct entry';
  if (estimateSource.estimation_method === 'ai') return draftSourceLabels.ai_estimate;
  if (estimateSource.estimation_method === 'catalog') return draftSourceLabels.catalog_estimate;
  return 'Meal estimate';
}
