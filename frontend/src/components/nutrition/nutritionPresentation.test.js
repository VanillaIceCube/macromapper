import {
  draftFoodSourceLabel,
  proposalProvenanceLabel,
  foodEvidenceLabel,
  macroCalorieSegments,
  NUTRIENT_FIELDS,
} from './nutritionPresentation';

test.each([
  ['ai', 'Internal AI Estimate'],
  ['catalog', 'Catalog Estimate'],
  [undefined, 'Meal estimate'],
])('labels the %s proposal during review', (method, label) => {
  expect(proposalProvenanceLabel(method)).toBe(label);
});

describe('nutrition presentation', () => {
  test('retains nutrient labels and semantic colors on calculated macro segments', () => {
    expect(NUTRIENT_FIELDS.find(({ key }) => key === 'carbohydrates')).toMatchObject({
      label: 'Carbs',
      unit: 'g',
      color: 'var(--carbohydrate-color)',
      caloriesPerGram: 4,
    });
    const segments = macroCalorieSegments({ protein: 10, carbohydrates: 20, fat: 5 });
    expect(segments[1]).toMatchObject({
      key: 'carbohydrates',
      label: 'Carbs',
      color: 'var(--carbohydrate-color)',
      grams: 20,
      calories: 80,
    });
  });
});

test.each([
  ['source_backed_ai_ingredients', 'Official parent; AI ingredients'],
  ['partially_source_backed', 'Partially source-backed estimate'],
  ['unverified', 'Official source · Unverified nutrients'],
  ['legacy_unverified', 'Legacy official; evidence unrecorded'],
])(
  'uses the same evidence wording for catalog, saved and draft foods with %s evidence',
  (status, label) => {
    expect(
      foodEvidenceLabel({ nutrient_provenance: { status }, holistic_provenance: 'official' }),
    ).toBe(label);
    expect(
      draftFoodSourceLabel({ nutrient_provenance: { status }, source_kind: 'official_verified' }),
    ).toBe(label);
  },
);

test.each([
  ['official_verified', 'official_verified', 'Internal AI Estimate · Verified nutrients'],
  ['source_backed_ai_ingredients', 'official_verified', 'Internal AI Estimate · Verified totals'],
  ['partially_source_backed', 'internal_ai_estimate', 'Internal AI Estimate · Partially verified'],
  ['internal_ai_estimate', 'internal_ai_estimate', 'Internal AI Estimate'],
])('keeps AI attribution for %s in the catalog, diary and draft', (status, sourceKind, label) => {
  const item = {
    holistic_provenance: 'internal_ai_estimate',
    nutrient_provenance: { status },
    confidence_score: '0.999',
  };
  expect(foodEvidenceLabel(item)).toBe(label);
  expect(draftFoodSourceLabel({ ...item, source_kind: sourceKind })).toBe(label);
});

test.each([
  ['external_ai_estimate', 'External AI Estimate'],
  ['user_entered', 'User Entered'],
])('labels unverified %s foods consistently in the catalog and draft', (provenance, label) => {
  const item = {
    holistic_provenance: provenance,
    source_kind: provenance,
    nutrient_provenance: { status: 'unverified' },
  };
  expect(foodEvidenceLabel(item)).toBe(label);
  expect(draftFoodSourceLabel(item)).toBe(label);
});

test('preserves the draft edit context on a user-adjusted estimate', () => {
  expect(draftFoodSourceLabel({ source_kind: 'user_modified_estimate' })).toBe('Adjusted by You');
  expect(
    foodEvidenceLabel({
      nutrient_provenance: { status: 'user_modified_estimate' },
      holistic_provenance: 'internal_ai_estimate',
    }),
  ).toBe('User Adjusted');
});
