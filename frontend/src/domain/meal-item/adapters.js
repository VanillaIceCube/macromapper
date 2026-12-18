import { portionOptions } from './portions';
import { nutrientArrayToValues } from '../nutrition/calculations';

let mealItemSequence = 0;

const nextKey = (prefix, identifier) => `${prefix}-${identifier}-${mealItemSequence++}`;

function sourceKind(provenance, evidence) {
  if (provenance === 'user_modified_estimate' || provenance === 'user_entered') return provenance;
  if (
    provenance === 'official' ||
    evidence?.status === 'official_verified' ||
    evidence?.status === 'source_backed_ai_components'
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
    selected_portion_key: options.some((option) => option.key === item.selected_portion_key)
      ? item.selected_portion_key
      : options.some((option) => option.key === item.serving_unit)
        ? item.serving_unit
        : options[0].key,
  };
};

const componentSnapshotToMealItem = (component) =>
  withPortionSelection({
    key: nextKey('meal-component', component.food_version_id || component.id),
    food_item_id: component.food_item_id,
    food_version: component.food_version_id,
    name: component.food_name || component.food_item_name,
    producer: component.producer || '',
    origin: component.origin,
    product_code: component.product_code || '',
    natural_servings: component.natural_servings || [],
    servings: String(component.servings ?? '1'),
    serving_quantity: component.serving_quantity || '1',
    serving_unit: component.serving_unit || 'serving',
    serving_label: component.serving_label || 'one serving',
    serving_weight_grams: component.serving_weight_grams ?? null,
    serving_volume_ml: component.serving_volume_ml ?? null,
    portion_options: component.portion_options || [],
    selected_portion_key: component.selected_portion_key,
    provenance: component.provenance || 'community_estimate',
    source_kind: sourceKind(component.provenance, component.evidence),
    evidence: component.evidence,
    confidence_score: component.confidence_score,
    nutrients: nutrientArrayToValues(component.nutrients),
    sources: component.sources || [],
    components: (component.components || []).map(componentSnapshotToMealItem),
  });

export const catalogFoodToMealItem = (food) => {
  const version = food.current_version || {};
  const provenance =
    version.provenance || (food.visibility === 'private' ? 'user_entered' : 'community_estimate');
  return withPortionSelection({
    key: nextKey('meal-food', food.id),
    food_item_id: food.id,
    food_version: null,
    catalog_food_version: version.id,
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
    selected_portion_key: version.selected_portion_key,
    provenance,
    source_kind: sourceKind(provenance, version.evidence),
    evidence: version.evidence,
    confidence_score: version.confidence_score,
    nutrients: nutrientArrayToValues(version.nutrients),
    sources: (version.sources || []).map((source) => ({
      ...source,
      is_official: source.is_official === true,
    })),
    components: (version.components || []).map(componentSnapshotToMealItem),
  });
};

export const proposalItemToMealItem = (item) => {
  const normalized = withPortionSelection({
    ...item,
    key: item.key,
    food_version: item.food_version_id,
    catalog_food_version: item.food_version_id,
    nutrients: Array.isArray(item.nutrients)
      ? nutrientArrayToValues(item.nutrients)
      : item.nutrients || {},
    sources: item.sources || [],
    components: (item.components || []).map(proposalItemToMealItem),
  });
  return normalized;
};

export const mealItemToProposalItem = (item) => ({
  key: item.key,
  food_item_id: item.food_item_id ?? null,
  food_version_id: item.food_version || item.catalog_food_version || null,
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
  selected_portion_key: item.selected_portion_key,
  provenance: item.provenance || 'community_estimate',
  source_kind: item.source_kind || sourceKind(item.provenance, item.evidence),
  confidence_score: item.confidence_score ?? null,
  is_user_modified: Boolean(item.is_user_modified),
  nutrients: item.nutrients || {},
  sources: item.sources || [],
  components: (item.components || []).map(mealItemToProposalItem),
});

export const savedMealItemToEditableMealItem = (item) => {
  const servings = Number(item.servings);
  return withPortionSelection({
    key: nextKey('saved-meal-item', item.id || item.food_item_id),
    food_item_id: item.food_item_id,
    food_version: item.food_version_id,
    name: item.food_name,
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
    selected_portion_key: item.selected_portion_key,
    provenance: item.provenance,
    source_kind: sourceKind(item.provenance, item.evidence),
    evidence: item.evidence,
    confidence_score: item.confidence_score,
    nutrients: nutrientArrayToValues(item.nutrients, servings),
    sources: item.sources || [],
    components: (item.component_snapshot || []).map(componentSnapshotToMealItem),
  });
};
