import { portionOptions } from './portions';
import { nutrientArrayToValues } from '../nutrition/calculations';

let mealItemSequence = 0;

const nextKey = (prefix, identifier) => `${prefix}-${identifier}-${mealItemSequence++}`;

function sourceKind(provenance, evidence) {
  if (provenance === 'user_modified_estimate' || provenance === 'user_entered') return provenance;
  if (
    evidence?.status === 'official_verified' ||
    evidence?.status === 'source_backed_ai_ingredients'
  ) {
    return 'official_verified';
  }
  return provenance === 'ai_estimate' ? 'ai_estimate' : 'catalog_estimate';
}

const withPortionSelection = (item) => {
  const options = portionOptions(item);
  return {
    ...item,
    portion_options: options,
    portion_key: options.some((option) => option.key === item.portion_key)
      ? item.portion_key
      : options.some((option) => option.key === item.serving_unit)
        ? item.serving_unit
        : options[0].key,
  };
};

const ingredientSnapshotToMealItem = (ingredient) =>
  withPortionSelection({
    key: nextKey('meal-ingredient', ingredient.food_version_id || ingredient.id),
    food_item_id: ingredient.food_item_id,
    food_version_id: ingredient.food_version_id,
    name: ingredient.name,
    producer: ingredient.producer || '',
    origin: ingredient.origin,
    product_code: ingredient.product_code || '',
    natural_servings: ingredient.natural_servings || [],
    servings: String(ingredient.servings ?? '1'),
    serving_quantity: ingredient.serving_quantity || '1',
    serving_unit: ingredient.serving_unit || 'serving',
    serving_label: ingredient.serving_label || 'one serving',
    serving_weight_grams: ingredient.serving_weight_grams ?? null,
    serving_volume_ml: ingredient.serving_volume_ml ?? null,
    portion_options: ingredient.portion_options || [],
    portion_key: ingredient.portion_key,
    holistic_provenance: ingredient.holistic_provenance || 'community_estimate',
    source_kind: sourceKind(ingredient.holistic_provenance, ingredient.nutrient_provenance),
    nutrient_provenance: ingredient.nutrient_provenance,
    confidence_score: ingredient.confidence_score,
    nutrients: nutrientArrayToValues(ingredient.nutrients),
    sources: ingredient.sources || [],
    ingredients: (ingredient.ingredients || []).map(ingredientSnapshotToMealItem),
  });

export const catalogFoodToMealItem = (food) => {
  const version = food.submitted_version ?? food.current_version ?? {};
  const provenance =
    version.holistic_provenance ||
    (food.visibility === 'private' ? 'user_entered' : 'community_estimate');
  return withPortionSelection({
    key: nextKey('meal-food', food.id),
    food_item_id: food.id,
    food_version_id: version.id,
    name: food.name,
    producer: food.producer,
    origin: food.origin,
    product_code: food.product_code || '',
    natural_servings: version.natural_servings || [],
    servings: '1',
    serving_quantity: version.serving_quantity || '1',
    serving_unit: version.serving_unit || 'serving',
    serving_label: version.serving_label || 'one serving',
    serving_weight_grams: version.serving_weight_grams ?? null,
    serving_volume_ml: version.serving_volume_ml ?? null,
    portion_options: version.portion_options || [],
    portion_key: version.portion_key,
    holistic_provenance: provenance,
    source_kind: sourceKind(provenance, version.nutrient_provenance),
    nutrient_provenance: version.nutrient_provenance,
    confidence_score: version.confidence_score,
    nutrients: nutrientArrayToValues(version.nutrients),
    sources: (version.sources || []).map((source) => ({
      ...source,
      is_official: source.is_official === true,
    })),
    ingredients: (version.ingredients || []).map(ingredientSnapshotToMealItem),
  });
};

export const proposalItemToMealItem = (item) => {
  return withPortionSelection({
    ...item,
    key: item.key,
    nutrients: Array.isArray(item.nutrients)
      ? nutrientArrayToValues(item.nutrients)
      : item.nutrients || {},
    sources: item.sources || [],
    ingredients: (item.ingredients || []).map(proposalItemToMealItem),
  });
};

export const mealItemToProposalItem = (item) => ({
  key: item.key,
  food_item_id: item.food_item_id ?? null,
  food_version_id: item.food_version_id ?? null,
  name: item.name,
  producer: item.producer || '',
  origin: item.origin || 'generic',
  product_code: item.product_code || '',
  natural_servings: item.natural_servings || [],
  servings: String(item.servings ?? '1'),
  serving_quantity: item.serving_quantity || '1',
  serving_unit: item.serving_unit || 'serving',
  serving_label: item.serving_label || 'one serving',
  serving_weight_grams: item.serving_weight_grams ?? null,
  serving_volume_ml: item.serving_volume_ml ?? null,
  portion_options: item.portion_options || [],
  portion_key: item.portion_key,
  holistic_provenance: item.holistic_provenance || 'community_estimate',
  source_kind: item.source_kind || sourceKind(item.holistic_provenance, item.nutrient_provenance),
  confidence_score: item.confidence_score ?? null,
  is_user_modified: Boolean(item.is_user_modified),
  nutrients: item.nutrients || {},
  nutrient_provenance: item.nutrient_provenance,
  sources: (item.sources || []).map(
    ({ title, publisher, url, accessed_on, is_official, retrieved_facts }) => ({
      title,
      publisher,
      url,
      accessed_on,
      is_official,
      retrieved_facts,
    }),
  ),
  ingredients: (item.ingredients || []).map(mealItemToProposalItem),
});

export const savedMealItemToEditableMealItem = (item) => {
  const servings = Number(item.servings);
  return withPortionSelection({
    key: nextKey('saved-meal-item', item.id || item.food_item_id),
    food_item_id: item.food_item_id,
    food_version_id: item.food_version_id,
    name: item.name,
    producer: item.producer,
    origin: item.origin,
    product_code: item.product_code || '',
    natural_servings: item.natural_servings || [],
    servings: String(servings),
    serving_quantity: item.serving_quantity,
    serving_unit: item.serving_unit,
    serving_label: item.serving_label,
    serving_weight_grams: item.serving_weight_grams ?? null,
    serving_volume_ml: item.serving_volume_ml ?? null,
    portion_options: item.portion_options || [],
    portion_key: item.portion_key,
    holistic_provenance: item.holistic_provenance,
    source_kind: sourceKind(item.holistic_provenance, item.nutrient_provenance),
    nutrient_provenance: item.nutrient_provenance,
    confidence_score: item.confidence_score,
    nutrients: nutrientArrayToValues(item.nutrients, servings),
    sources: item.sources || [],
    ingredients: (item.ingredient_snapshot || []).map(ingredientSnapshotToMealItem),
  });
};
