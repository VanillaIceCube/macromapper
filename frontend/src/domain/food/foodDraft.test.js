import {
  draftNodes,
  foodPayload,
  newFood,
  recipeNutrition,
  replaceDraft,
  validateFood,
} from './foodDraft';

test('editing a deep ingredient scales each portion once and preserves sibling versions', () => {
  const seasoning = { ...newFood('Seasoning'), nutrients: { calories: '20', sodium: '0' } };
  const oil = { ...newFood('Oil'), ingredients: [{ draft: seasoning, servings: '0.5' }] };
  const rice = { ...newFood('Rice'), ingredients: [{ draft: oil, servings: '3' }] };
  const beans = {
    id: 17,
    visibility: 'public',
    current_version: { id: 71, nutrients: [{ key: 'calories', amount: '110' }] },
  };
  const bowl = {
    ...newFood('Bowl'),
    ingredients: [
      { food: beans, servings: '1' },
      { draft: rice, servings: '2' },
    ],
  };
  const selected = draftNodes(bowl).find(({ food }) => food.name === 'Seasoning');
  expect(selected.path).toEqual([1, 0, 0]);
  const edited = replaceDraft(bowl, selected.path, {
    ...selected.food,
    nutrients: { calories: '40', sodium: '0' },
  });
  const before = foodPayload(bowl).definition;
  const after = foodPayload(edited).definition;
  expect(before.nutrients).toEqual({ calories: '170', sodium: '0' });
  expect(after.nutrients).toEqual({ calories: '230', sodium: '0' });
  expect(after.ingredients[0]).toEqual({
    food_item_id: 17,
    food_version_id: 71,
    position: 0,
    servings: '1',
  });
  expect(after.ingredients[1].new_food.definition.nutrients.calories).toBe('60');
});

test('keeps manual values separate from the ordered ingredients in a private recipe', () => {
  const recipe = newFood('Porridge');
  recipe.nutrients = { calories: '900' };
  recipe.ingredients = ['public', 'private'].map((visibility, index) => ({
    food: {
      id: index + 1,
      visibility,
      current_version: { id: index + 10, nutrients: [{ key: 'calories', amount: '120' }] },
    },
    servings: index ? '0.5' : '1',
  }));
  expect(validateFood(recipe).ingredients).toMatch(/private ingredients/);
  recipe.visibility = 'private';
  expect(validateFood(recipe)).toEqual({});
  const totals = recipeNutrition(recipe.ingredients);
  const payload = foodPayload(recipe);
  expect(payload.definition.nutrients).toEqual(totals);
  expect(payload.definition.nutrients).toEqual({ calories: '180' });
  expect(payload.definition.ingredients).toEqual([
    { food_item_id: 1, food_version_id: 10, servings: '1', position: 0 },
    { food_item_id: 2, food_version_id: 11, servings: '0.5', position: 1 },
  ]);
  expect(recipe.nutrients.calories).toBe('900');
});

test.each([
  ['', 'Required'],
  ['.', 'Use a number'],
  ['0', 'More than 0'],
  ['-1', 'More than 0'],
  ['1234567', 'Max 6 digits'],
  ['0.00001', 'Max 4 decimals'],
  ['0.0001', undefined],
])('gives a specific hint for servings "%s"', (servings, message) => {
  const recipe = newFood('Rice');
  recipe.ingredients = [{ draft: newFood('Oil'), servings }];
  expect(validateFood(recipe)['servings-0']).toBe(message);
});

test('checks serving and nutrient precision and distinguishes missing values from zero', () => {
  const food = newFood('Water');
  expect(validateFood(food).nutrients).toBeTruthy();
  food.serving_quantity = '0.0001';
  food.nutrients = { calories: '0', sodium: '-1', protein: '0.00001', fat: ' ' };
  expect(Object.keys(validateFood(food)).sort()).toEqual(['protein', 'serving_quantity', 'sodium']);
});
