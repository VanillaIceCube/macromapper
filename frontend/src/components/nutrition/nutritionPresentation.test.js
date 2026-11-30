import {
  draftFoodSourceLabel,
  foodEvidenceLabel,
  macroCalorieSegments,
  NUTRIENT_FIELDS,
} from './nutritionPresentation';

describe('nutrition presentation', () => {
  test('retains nutrient labels and semantic colors on calculated macro segments', () => {
    expect(NUTRIENT_FIELDS.find(({ key }) => key === 'carbohydrates')).toMatchObject({
      label: 'Carbs',
      unit: 'g',
      note: '4 kcal per gram',
      color: 'var(--carbohydrate-color)',
      background: 'var(--atlas-mineral-soft)',
      caloriesPerGram: 4,
    });
    const segments = macroCalorieSegments({ protein: 10, carbohydrates: 20, fat: 5 });
    expect(segments[1]).toMatchObject({
      key: 'carbohydrates',
      label: 'carbs',
      displayLabel: 'Carbs',
      color: 'var(--carbohydrate-color)',
      grams: 20,
      calories: 80,
    });
  });
});

test.each([
  ['source_backed_ai_components', 'Official parent; AI components'],
  ['partially_source_backed', 'Partially source-backed estimate'],
  ['legacy_unverified', 'Legacy official; evidence unrecorded'],
])(
  'uses the same evidence wording for catalog, saved and draft foods with %s evidence',
  (status, label) => {
    expect(foodEvidenceLabel({ evidence: { status }, provenance: 'official' })).toBe(label);
    expect(draftFoodSourceLabel({ evidence: { status }, source_kind: 'official_verified' })).toBe(
      label,
    );
  },
);

test('preserves the draft edit context on a user-adjusted estimate', () => {
  expect(draftFoodSourceLabel({ source_kind: 'user_modified_estimate' })).toBe(
    'AI Estimate — Adjusted by You',
  );
  expect(
    foodEvidenceLabel({
      evidence: { status: 'user_modified_estimate' },
      provenance: 'ai_estimate',
    }),
  ).toBe('User Adjusted');
});
