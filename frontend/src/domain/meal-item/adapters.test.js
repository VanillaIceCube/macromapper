import {
  catalogFoodToMealItem,
  mealItemToProposalItem,
  proposalItemToMealItem,
  savedMealItemToEditableMealItem,
} from './adapters';
import { servingAmountValue } from './portions';
import { itemNutrientTotal } from '../nutrition';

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
    nutrient_provenance: { status: 'official_verified' },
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

describe('meal item adapters', () => {
  test.each(['user_entered', 'external_ai_estimate'])(
    'retains %s on a public food when sending it for review',
    (provenance) => {
      const current_version = {
        ...catalogFood.current_version,
        holistic_provenance: provenance,
        nutrient_provenance: { status: 'unverified' },
      };
      const item = catalogFoodToMealItem({ ...catalogFood, current_version });
      expect(mealItemToProposalItem(item)).toMatchObject({
        holistic_provenance: provenance,
        source_kind: provenance,
      });
    },
  );

  test.each([
    ['official_verified', 'official_verified'],
    ['source_backed_ai_ingredients', 'official_verified'],
    ['partially_source_backed', 'internal_ai_estimate'],
    ['internal_ai_estimate', 'internal_ai_estimate'],
  ])('keeps AI provenance independent of %s evidence', (status, sourceKind) => {
    const evidence = { status };
    const version = {
      ...catalogFood.current_version,
      holistic_provenance: 'internal_ai_estimate',
      nutrient_provenance: evidence,
      ingredients: [
        {
          ...catalogFood.current_version.ingredients[0],
          holistic_provenance: 'internal_ai_estimate',
          nutrient_provenance: evidence,
        },
      ],
    };
    const item = catalogFoodToMealItem({ ...catalogFood, current_version: version });
    const saved = savedMealItemToEditableMealItem({ ...version, servings: '1' });
    const expected = { holistic_provenance: 'internal_ai_estimate', source_kind: sourceKind };
    expect(item).toMatchObject({ ...expected, nutrient_provenance: evidence });
    expect(item.ingredients[0]).toMatchObject(expected);
    expect(saved).toMatchObject(expected);
    expect(mealItemToProposalItem(item)).toMatchObject(expected);
  });

  test('assigns independent editor keys when the same catalog food is added twice', () => {
    const first = catalogFoodToMealItem(catalogFood);
    const second = catalogFoodToMealItem(catalogFood);

    expect(
      new Set([first.key, second.key, first.ingredients[0].key, second.ingredients[0].key]).size,
    ).toBe(4);
    expect(first.food_item_id).toBe(second.food_item_id);
    expect(first.ingredients[0].food_version_id).toBe(second.ingredients[0].food_version_id);
    expect(catalogFood).not.toHaveProperty('key');
  });

  test.each(['public', 'private'])(
    'opens an unversioned %s food without inventing nutrient data',
    (visibility) => {
      const item = catalogFoodToMealItem({ id: 1, name: 'New food', visibility });

      expect(item).toMatchObject({
        name: 'New food',
        food_item_id: 1,
        servings: '1',
        serving_unit: 'serving',
        portion_key: 'base',
        holistic_provenance: 'user_entered',
        source_kind: 'user_entered',
        nutrients: {},
        sources: [],
        ingredients: [],
      });
      expect(servingAmountValue(item)).toBe('1');
      expect(itemNutrientTotal(item, 'calories')).toBeNull();
    },
  );

  test.each([
    ['g', 'g'],
    ['bowl', 'base'],
  ])('recovers an obsolete selection using the available %s portions', (unit, selectedKey) => {
    const item = proposalItemToMealItem({
      key: 'proposal',
      servings: '2',
      serving_unit: unit,
      portion_key: 'removed-size',
      portion_options: [
        { key: 'base', label: 'One serving', serving_multiplier: '1' },
        { key: 'g', label: 'g', serving_multiplier: '0.01' },
      ],
      nutrients: [{ key: 'calories', amount: '95' }],
    });

    expect(item.portion_key).toBe(selectedKey);
    expect(item.servings).toBe('2');
    expect(itemNutrientTotal(item, 'calories')).toBe(190);
    expect(mealItemToProposalItem(item).portion_key).toBe(selectedKey);
  });

  test('keeps saved natural serving selection and nutrition snapshots', () => {
    const saved = savedMealItemToEditableMealItem({
      id: 21,
      food_item_id: 7,
      food_version_id: 9,
      name: 'Red apple',
      servings: '3',
      serving_unit: 'item',
      serving_label: 'one small apple',
      portion_key: 'size:large',
      portion_options: [
        { key: 'size:small', label: 'Small', serving_multiplier: '1' },
        { key: 'size:large', label: 'Large', serving_multiplier: '1.5' },
      ],
      nutrients: [{ key: 'calories', amount: '300' }],
      ingredient_snapshot: [],
    });
    expect(servingAmountValue(saved)).toBe('2');
    expect(itemNutrientTotal(saved, 'calories')).toBe(300);
    expect(mealItemToProposalItem(saved).portion_key).toBe('size:large');
  });

  test('preserves proposal identifiers, provenance, confidence, and nested sources', () => {
    const source = { title: 'Official source', url: 'https://example.com/food' };
    const proposal = {
      key: 'proposal',
      food_item_id: 7,
      food_version_id: 9,
      name: 'Meal',
      servings: '2',
      holistic_provenance: 'user_modified_estimate',
      source_kind: 'user_modified_estimate',
      confidence_score: '0.87',
      product_code: 'apple-123',
      natural_servings: [{ key: 'small', label: 'Small', weight_grams: '149' }],
      nutrients: { calories: '100' },
      portion_key: 'half',
      portion_options: [
        { key: 'base', label: 'one serving', serving_multiplier: '1' },
        { key: 'half', label: 'half serving', serving_multiplier: '0.5' },
      ],
      sources: [source],
      ingredients: [
        {
          key: 'ingredient',
          food_item_id: 8,
          food_version_id: 10,
          servings: '1',
          holistic_provenance: 'official',
          confidence_score: null,
          nutrients: { calories: '50' },
          sources: [source],
          ingredients: [],
        },
      ],
    };

    const roundTrip = mealItemToProposalItem(proposalItemToMealItem(proposal));
    expect(roundTrip).toMatchObject(proposal);
    expect(roundTrip.sources).toEqual([source]);
    expect(roundTrip.ingredients[0].sources).toEqual([source]);
  });
  test('normalizes catalog foods for the meal builder', () => {
    const mealItem = catalogFoodToMealItem(catalogFood);

    expect(mealItem).toMatchObject({
      food_item_id: 7,
      food_version_id: 9,
      source_kind: 'official_verified',
      nutrients: { calories: '95' },
      portion_key: 'base',
    });
    expect(mealItem.ingredients[0]).toMatchObject({
      food_item_id: 8,
      food_version_id: 10,
      name: 'Apple flesh',
      nutrients: { calories: '95' },
    });
    expect(itemNutrientTotal(mealItem.ingredients[0], 'calories')).toBe(95);
    expect(itemNutrientTotal(mealItem, 'calories')).toBe(95);
  });

  test('normalizes saved total nutrients back to per-serving editor values', () => {
    const saved = savedMealItemToEditableMealItem({
      id: 21,
      food_item_id: 7,
      food_version_id: 9,
      name: 'Apple',
      producer: '',
      servings: '2',
      serving_quantity: '1',
      serving_unit: 'item',
      serving_label: 'one apple',
      holistic_provenance: 'user_entered',
      nutrients: [{ key: 'calories', amount: '190' }],
      ingredient_snapshot: [],
    });

    expect(saved).toMatchObject({
      food_item_id: 7,
      food_version_id: 9,
      servings: '2',
      nutrients: { calories: '95' },
      source_kind: 'user_entered',
    });
  });

  test('preserves ingredient nutrients when normalizing a saved composite item', () => {
    const saved = savedMealItemToEditableMealItem({
      id: 22,
      food_item_id: 10,
      food_version_id: 12,
      name: 'Avocado toast',
      producer: '',
      servings: '1',
      serving_quantity: '1',
      serving_unit: 'item',
      serving_label: 'one serving',
      holistic_provenance: 'user_entered',
      nutrients: [{ key: 'calories', amount: '220' }],
      ingredient_snapshot: [
        {
          food_item_id: 11,
          food_version_id: 13,
          name: 'Avocado',
          servings: '1',
          nutrients: [{ key: 'calories', amount: '160' }],
          ingredients: [],
        },
        {
          food_item_id: 12,
          food_version_id: 14,
          name: 'Toast',
          servings: '1',
          nutrients: [{ key: 'calories', amount: '60' }],
          ingredients: [],
        },
      ],
    });

    expect(
      saved.ingredients.map((ingredient) => itemNutrientTotal(ingredient, 'calories')),
    ).toEqual([160, 60]);
    expect(itemNutrientTotal(saved, 'calories')).toBe(220);
  });
});
