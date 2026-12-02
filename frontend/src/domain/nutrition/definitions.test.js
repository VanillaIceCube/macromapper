import { NUTRIENT_FIELDS, PRIMARY_NUTRIENT_FIELDS, MACRO_CALORIE_FIELDS } from './definitions';

test('uses the display units and primary nutrient order expected by the diary', () => {
  expect(Object.fromEntries(NUTRIENT_FIELDS.map(({ key, unit }) => [key, unit]))).toEqual({
    calories: 'kcal',
    protein: 'g',
    carbohydrates: 'g',
    fat: 'g',
    fiber: 'g',
    sugar: 'g',
    sodium: 'mg',
    cholesterol: 'mg',
  });
  expect(PRIMARY_NUTRIENT_FIELDS.map(({ key }) => key)).toEqual([
    'calories',
    'protein',
    'carbohydrates',
    'fat',
  ]);
});

test('assigns calorie conversion factors only to the three energy-yielding macros', () => {
  expect(MACRO_CALORIE_FIELDS).toEqual([
    { key: 'protein', caloriesPerGram: 4 },
    { key: 'carbohydrates', caloriesPerGram: 4 },
    { key: 'fat', caloriesPerGram: 9 },
  ]);
});
