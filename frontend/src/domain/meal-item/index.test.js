import {
  catalogFoodToMealItem,
  mealItemToProposalItem,
  proposalItemToMealItem,
  savedMealItemToEditableMealItem,
  changeMealItemServings,
} from './index';
import { itemNutrientTotal } from '../nutrition';

const editableLeaf = (overrides = {}) => ({
  key: 'food',
  name: 'Food',
  servings: '2',
  serving_quantity: '1',
  serving_unit: 'item',
  serving_label: 'one item',
  portion_key: 'half',
  portion_options: [
    { key: 'base', label: 'one item', serving_multiplier: '1' },
    { key: 'half', label: 'half item', serving_multiplier: '0.5' },
  ],
  nutrients: { calories: '100' },
  ingredients: [],
  ...overrides,
});

const catalogFood = {
  id: 7,
  name: 'Apple',
  producer: 'Orchard',
  origin: 'branded',
  visibility: 'public',
  current_version: {
    id: 9,
    serving_quantity: '1',
    serving_unit: 'item',
    serving_label: 'one apple',
    holistic_provenance: 'official',
    confidence_score: '0.98',
    portion_options: [],
    nutrients: [{ key: 'calories', amount: '95' }],
    sources: [{ title: 'Official source', url: 'https://example.com/apple' }],
    ingredients: [
      {
        id: 11,
        food_item_id: 8,
        food_version_id: 10,
        name: 'Apple flesh',
        servings: '1',
        nutrients: [{ key: 'calories', amount: '95' }],
        ingredients: [],
      },
    ],
  },
};

describe('meal item public API workflows', () => {
  const official = () =>
    editableLeaf({
      key: 'parent',
      servings: '1',
      source_kind: 'official_verified',
      holistic_provenance: 'official',
      nutrients: { calories: '710' },
      nutrient_provenance: {
        status: 'source_backed_ai_ingredients',
        nutrients: { calories: { status: 'official_verified' } },
      },
      ingredients: [editableLeaf({ key: 'child', servings: '1', nutrients: { calories: '400' } })],
    });

  test('retains full recipe ingredients and scales only the consumed parent', () => {
    const recipe = editableLeaf({
      key: 'recipe',
      servings: '0.75',
      portion_key: 'base',
      ingredients: [
        editableLeaf({ key: 'tomatoes', servings: '3', nutrients: { calories: '20' } }),
        editableLeaf({ key: 'chips', servings: '2', nutrients: { calories: '100' } }),
      ],
    });
    expect(itemNutrientTotal(recipe, 'calories')).toBe(195);
    const half = changeMealItemServings([recipe], 'recipe', '0.5', recipe)[0];
    expect(itemNutrientTotal(half, 'calories')).toBe(130);
    expect(half.ingredients).toEqual(recipe.ingredients);
    const reloaded = proposalItemToMealItem(mealItemToProposalItem(half));
    expect(itemNutrientTotal(reloaded, 'calories')).toBe(130);
    expect(reloaded.ingredients.map((item) => item.servings)).toEqual(['3', '2']);
  });

  test('retains official direct parent values across catalog and diary adapters', () => {
    const food = {
      ...catalogFood,
      current_version: {
        ...catalogFood.current_version,
        nutrient_provenance: official().nutrient_provenance,
        nutrients: [{ key: 'calories', amount: '710' }],
        sources: [{ title: 'Secondary', url: 'https://example.com', is_official: false }],
      },
    };
    const item = catalogFoodToMealItem(food);
    expect(itemNutrientTotal(item, 'calories')).toBe(710);
    expect(item.sources[0].is_official).toBe(false);
    const saved = savedMealItemToEditableMealItem({
      ...official(),
      id: 1,
      name: 'Pizza',
      nutrients: [{ key: 'calories', amount: '1420' }],
      servings: '2',
      ingredient_snapshot: [],
    });
    expect(itemNutrientTotal(saved, 'calories')).toBe(1420);
    expect(saved.nutrient_provenance.status).toBe('source_backed_ai_ingredients');
  });
});
