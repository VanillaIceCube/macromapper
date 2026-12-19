import { act, fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { renderWithProviders } from '../../test-helpers/utils';
import {
  changeMealItemNutrient,
  changeMealItemPortion,
  changeMealPortionValue,
  removeMealItemFromTree,
} from '../../domain/meal-item';
import MealItemEditorList from './MealItemEditorList';
import { mealNutrientValues } from '../../domain/nutrition';

const apple = {
  key: 'apple',
  name: 'Red apple',
  servings: '2',
  serving_unit: 'item',
  portion_key: 'size:small',
  portion_options: [
    { key: 'size:small', label: 'Small', serving_multiplier: '1' },
    { key: 'size:medium', label: 'Medium', serving_multiplier: '1.2' },
    { key: 'size:large', label: 'Large', serving_multiplier: '1.5' },
  ],
  nutrients: { calories: '80' },
  ingredients: [],
};

function EditableRow({ initialItem, others = [] }) {
  const [draft, setDraft] = useState([initialItem, ...others]);
  const [preview, setPreview] = useState(null);
  const items = preview ? changeMealPortionValue(draft, preview) : draft;
  return (
    <MealItemEditorList
      items={items}
      onEditPortion={(edit, commit) => {
        if (commit && edit) setDraft((current) => changeMealPortionValue(current, edit));
        setPreview(commit ? null : edit);
      }}
      mealTotals={mealNutrientValues(items)}
      onPortionChange={(key, portion) =>
        setDraft((current) => changeMealItemPortion(current, key, portion))
      }
      onRemove={({ key }) => setDraft((current) => removeMealItemFromTree(current, key))}
    />
  );
}

describe('meal item food and portion presentation', () => {
  test('keeps the apple name and count when selecting larger natural portions', async () => {
    const user = userEvent.setup();
    renderWithProviders(<EditableRow initialItem={apple} />);

    expect(screen.getByText('Red apple')).toBeVisible();
    expect(screen.getByRole('spinbutton', { name: /^Quantity for / })).toHaveValue(2);
    expect(screen.getByRole('combobox', { name: 'Serving unit for Red apple' })).toHaveTextContent(
      'Small',
    );
    expect(screen.getByRole('spinbutton', { name: 'Calories for Red apple' })).toHaveValue(160);
    expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('160 kcal');

    await user.click(screen.getByRole('combobox', { name: 'Serving unit for Red apple' }));
    await user.click(screen.getByRole('option', { name: 'Medium' }));
    expect(screen.getByRole('spinbutton', { name: /^Quantity for / })).toHaveValue(2);
    expect(screen.getByRole('spinbutton', { name: 'Calories for Red apple' })).toHaveValue(192);

    await user.click(screen.getByRole('combobox', { name: 'Serving unit for Red apple' }));
    await user.click(screen.getByRole('option', { name: 'Large' }));
    expect(screen.getByRole('spinbutton', { name: /^Quantity for / })).toHaveValue(2);
    expect(screen.getByRole('spinbutton', { name: 'Calories for Red apple' })).toHaveValue(240);
    expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('240 kcal');
    expect(screen.getByText('Red apple')).toBeVisible();
  });

  test('labels full recipe ingredient amounts while retaining the consumed fraction', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <EditableRow
        initialItem={{
          key: 'recipe',
          name: 'Chilaquiles',
          servings: '0.75',
          ingredients: [
            {
              ...apple,
              name: 'Tomato',
              servings: '3',
              nutrients: { ...apple.nutrients, protein: 2, fiber: 2, sugar: 4, cholesterol: 0 },
            },
          ],
        }}
      />,
    );

    expect(screen.getByRole('spinbutton', { name: 'Calories for Chilaquiles' })).toHaveValue(180);
    await user.click(screen.getByRole('button', { name: '1 ingredient in Chilaquiles' }));
    expect(screen.queryByLabelText('Calories for Chilaquiles')).not.toBeInTheDocument();
    expect(screen.queryByText('1 ingredient')).not.toBeInTheDocument();
    expect(screen.getByRole('spinbutton', { name: 'Calories for Tomato' })).toHaveValue(240);
    expect(screen.getByRole('spinbutton', { name: /^Quantity for / })).toHaveValue(3);

    await user.click(screen.getByRole('button', { name: 'Show details for Tomato' }));
    expect(
      screen.getByText(
        'Ingredient portions are for one full recipe. Nutrition details reflect the amount eaten.',
      ),
    ).toBeVisible();
    const nutrients = within(screen.getByLabelText('Additional food nutrients for Tomato'));
    expect(nutrients.getByText('4.5 g')).toBeVisible();
    expect(nutrients.getByText('9 g')).toBeVisible();
    expect(nutrients.getByText('0 mg')).toBeVisible();
    const protein = screen.getByRole('spinbutton', { name: 'Protein for Tomato' });
    expect(protein).toHaveValue(4.5);
    await user.click(protein);
    fireEvent.change(protein, { target: { value: '6' } });
    await user.keyboard('{Enter}');
    expect(protein).toHaveValue(6);
    const ingredientCalories = screen.getByRole('spinbutton', { name: 'Calories for Tomato' });
    expect(ingredientCalories).toHaveValue(240);
    await user.click(ingredientCalories);
    fireEvent.change(ingredientCalories, { target: { value: '200' } });
    expect(screen.getByLabelText('Total calories for Chilaquiles')).toHaveTextContent('150 kcal');
    await user.keyboard('{Enter}');
    await user.click(screen.getByRole('button', { name: 'Meal items' }));
    expect(screen.getByRole('spinbutton', { name: /^Quantity for / })).toHaveValue(0.75);
    expect(screen.getByRole('spinbutton', { name: 'Calories for Chilaquiles' })).toHaveValue(150);
    await user.click(screen.getByRole('button', { name: 'Details for Chilaquiles', exact: true }));
    expect(screen.getByRole('group', { name: 'Chilaquiles macro quantities' })).toHaveTextContent(
      '6 g',
    );
  });

  test('keeps nested edits and returns to the parent after the last ingredient is removed', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <EditableRow
        initialItem={{
          key: 'wrap',
          name: 'Wrap',
          servings: '0.5',
          ingredients: [
            {
              key: 'salsa',
              name: 'Salsa',
              servings: '1',
              ingredients: [
                {
                  key: 'tomato',
                  name: 'Tomato',
                  servings: '1',
                  nutrients: { calories: 20, protein: 1 },
                },
              ],
            },
            { ...apple, name: 'Tortilla', key: 'tortilla', servings: '1' },
          ],
        }}
        others={[{ ...apple, name: 'Side salad' }]}
      />,
    );
    await user.click(screen.getByRole('button', { name: '2 ingredients in Wrap' }));
    expect(screen.getByLabelText('Total calories for Wrap')).toHaveTextContent('50 kcal');
    await user.click(screen.getByRole('button', { name: '1 ingredient in Salsa' }));
    expect(screen.getByLabelText('Total calories for Salsa')).toHaveTextContent('20 kcal');
    expect(screen.queryByText('Tortilla')).not.toBeInTheDocument();
    await user.click(screen.getByRole('spinbutton', { name: 'Quantity for Tomato' }));
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Quantity for Tomato' }), {
      target: { value: '1.5' },
    });
    expect(screen.getByLabelText('Total calories for Salsa')).toHaveTextContent('30 kcal');
    await user.click(screen.getByRole('button', { name: 'Wrap' }));
    expect(screen.getByLabelText('Total calories for Wrap')).toHaveTextContent('55 kcal');
    expect(screen.getByRole('spinbutton', { name: 'Calories for Salsa' })).toHaveValue(30);
    await user.click(screen.getByRole('button', { name: 'Show details for Salsa' }));
    expect(screen.getByLabelText('Salsa macro quantities')).toHaveTextContent('0.75 g');
    await user.click(screen.getByRole('button', { name: 'Meal items' }));
    expect(screen.getByRole('spinbutton', { name: 'Calories for Wrap' })).toHaveValue(55);
    await user.click(screen.getByRole('button', { name: '2 ingredients in Wrap' }));
    await user.click(screen.getByRole('button', { name: '1 ingredient in Salsa' }));
    expect(screen.getByRole('button', { name: 'Details for Tomato' })).toHaveAttribute(
      'aria-expanded',
      'false',
    );
    await user.click(screen.getByRole('button', { name: 'Remove Tomato' }));
    expect(screen.getByRole('heading', { name: 'Wrap' })).toBeVisible();
    expect(screen.getByLabelText('Total calories for Wrap')).toHaveTextContent('40 kcal');
    expect(screen.getByRole('list', { name: 'Ingredients in Wrap' })).toHaveTextContent('Tortilla');
    expect(screen.queryByRole('button', { name: '1 ingredient in Salsa' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Details for Salsa' }));
    await user.click(screen.getByRole('button', { name: 'Remove Salsa' }));
    await user.click(screen.getByRole('button', { name: 'Meal items' }));
    expect(screen.getByRole('spinbutton', { name: 'Calories for Wrap' })).toHaveValue(40);
    expect(screen.getByText('Side salad')).toBeVisible();
  });
});

const row = (overrides = {}) => ({
  key: 'pizza',
  name: 'Costco Pizza',
  servings: '1',
  serving_quantity: '1',
  serving_unit: 'item',
  serving_label: '1 slice',
  nutrients: { calories: '710' },
  source_kind: 'official_verified',
  confidence_score: '.98',
  ingredients: [],
  ...overrides,
});

const renderRow = (item) => renderWithProviders(<EditableRow initialItem={item} />);

async function details(name) {
  await userEvent.click(screen.getByRole('button', { name: `Details for ${name}` }));
}

test('explains official parent, AI ingredients, nutrient coverage and confidence with linked evidence', async () => {
  renderRow(
    row({
      nutrient_provenance: {
        status: 'source_backed_ai_ingredients',
        research_status: 'found',
        confidence: { model: 0.98, nutrient_provenance: null, combined: 0.5 },
        nutrients: {
          calories: { status: 'official_verified' },
          sugar: { status: 'internal_ai_estimate' },
        },
      },
      sources: [
        { title: 'Costco nutrition', url: 'https://www.costco.com/nutrition', is_official: true },
      ],
      ingredients: [
        row({
          key: 'crust',
          name: 'Crust',
          source_kind: 'internal_ai_estimate',
          confidence_score: '.5',
        }),
      ],
    }),
  );
  await details('Costco Pizza');
  expect(screen.getByText('Official parent; AI ingredients')).toBeVisible();
  expect(
    screen.getByText('Official source for parent; ingredients estimated by AI.'),
  ).toBeVisible();
  expect(screen.getByText('calories: Official source verified')).toBeVisible();
  expect(screen.getByText('sugar: Internal AI estimate')).toBeVisible();
  expect(screen.getByText(/Combined confidence: 50%/)).toBeVisible();
  expect(screen.getByRole('link', { name: 'Costco nutrition' })).toHaveAttribute(
    'href',
    'https://www.costco.com/nutrition',
  );
  await userEvent.click(screen.getByRole('button', { name: '1 ingredient in Costco Pizza' }));
  await details('Crust');
  expect(screen.getByText('Internal AI Estimate')).toBeVisible();
});

test.each([
  ['no_source_found', 'No matching nutrition source found'],
  ['failed', 'Nutrition source retrieval failed'],
])('shows %s research warning', async (status, message) => {
  renderRow(
    row({
      nutrient_provenance: { status: 'internal_ai_estimate', research_status: status },
      source_kind: 'internal_ai_estimate',
    }),
  );
  await details('Costco Pizza');
  expect(screen.getByRole('status')).toHaveTextContent(message);
});

test('renders unknown legacy classification safely', async () => {
  renderRow(row({ source_kind: 'unknown_old_value' }));
  await details('Costco Pizza');
  expect(screen.getByText('Unknown')).toBeVisible();
});

test('does not present an unrecorded legacy official claim as verified', async () => {
  renderRow(
    row({ nutrient_provenance: { status: 'legacy_unverified', research_status: 'not_recorded' } }),
  );
  await details('Costco Pizza');
  expect(screen.getByText('Legacy official; evidence unrecorded')).toBeVisible();
  expect(screen.queryByText('Official / Verified')).not.toBeInTheDocument();
});

test('identifies a manually entered zero without claiming AI or official verification', async () => {
  renderRow(
    row({
      source_kind: 'user_entered',
      holistic_provenance: 'user_entered',
      nutrients: { calories: '710', sugar: '0' },
      confidence_score: null,
      nutrient_provenance: {
        status: 'unverified',
        nutrients: { sugar: { status: 'user_entered' } },
      },
    }),
  );
  await details('Costco Pizza');
  expect(screen.getByText('sugar: User entered')).toBeVisible();
  expect(screen.queryByText(/Official source verified/)).not.toBeInTheDocument();
});

test('clears prior model and combined confidence after editing nutrition', async () => {
  const item = row({
    nutrient_provenance: {
      status: 'official_verified',
      confidence: { model: 0.98, nutrient_provenance: null, combined: 0.5 },
    },
  });
  const edited = changeMealItemNutrient([item], item.key, 'calories', '600')[0];
  renderRow(edited);
  await details('Costco Pizza');
  expect(edited.nutrient_provenance.confidence).toEqual({
    model: null,
    evidence: null,
    combined: null,
  });
  expect(screen.queryByText(/Combined confidence: 50%/)).not.toBeInTheDocument();
  const source = within(screen.getByLabelText('Costco Pizza source details'));
  expect(source.getByText('Not scored')).toBeVisible();
  expect(source.queryByText('98%')).not.toBeInTheDocument();
});

test('shows calories beside each portion and updates bars and macro quantities when it changes', async () => {
  const user = userEvent.setup();
  const oats = row({
    key: 'oats',
    name: 'Oats',
    nutrients: { calories: 200, protein: 10, carbohydrates: 40, fat: 0 },
  });
  const yogurt = row({
    key: 'yogurt',
    name: 'Yogurt',
    nutrients: {
      calories: 100,
      protein: 10,
      carbohydrates: 10,
      fiber: 0.5,
      sugar: 3.25,
      cholesterol: 7,
    },
  });
  renderWithProviders(<EditableRow initialItem={oats} others={[yogurt]} />);
  const bar = (name) =>
    screen.getByRole('img', { name: new RegExp(`^${name} macro calorie stack`) }).firstElementChild;
  expect(bar('Oats')).toHaveStyle({ width: '100%' });
  expect(bar('Yogurt')).toHaveStyle({ width: '50%' });
  expect(screen.getByRole('spinbutton', { name: 'Calories for Yogurt' })).toHaveValue(100);
  expect(screen.queryByLabelText(/of meal calories$/)).not.toBeInTheDocument();
  const toggle = screen.getByRole('button', { name: 'Show macro breakdown for Yogurt' });
  act(() => toggle.focus());
  await user.keyboard('{Enter}');
  const details = within(screen.getByRole('group', { name: 'Yogurt share of meal macros' }));
  expect(details.getByText('50%')).toBeVisible();
  expect(details.getByText('20%')).toBeVisible();
  const extra = within(screen.getByLabelText('Additional food nutrients for Yogurt'));
  expect(extra.getByText('0.5 g')).toBeVisible();
  expect(extra.getByText('3.25 g')).toBeVisible();
  expect(extra.getByText('7 mg')).toBeVisible();
  const count = within(screen.getByRole('group', { name: 'Portion of Yogurt' })).getByRole(
    'spinbutton',
    { name: 'Quantity for Yogurt' },
  );
  fireEvent.change(count, { target: { value: '4' } });
  expect(screen.getByRole('spinbutton', { name: 'Calories for Yogurt' })).toHaveValue(400);
  expect(bar('Yogurt')).toHaveStyle({ width: '100%' });
  expect(bar('Oats')).toHaveStyle({ width: '50%' });
  expect(details.getByText('80%')).toBeVisible();
  expect(details.getByText('50%')).toBeVisible();
  expect(details.getAllByDisplayValue('40')).toHaveLength(2);
  expect(extra.getByText('2 g')).toBeVisible();
  expect(extra.getByText('13 g')).toBeVisible();
  expect(extra.getByText('28 mg')).toBeVisible();
  expect(toggle).toHaveAttribute('aria-expanded', 'true');
});

test.each([
  ['Snack', { nutrients: { calories: '50', protein: '3', carbohydrates: '4', fat: '1' } }, 100],
  [
    'Recipe',
    {
      ingredients: [
        row({ nutrients: { calories: '100', protein: '3', carbohydrates: '4', fat: '1' } }),
      ],
    },
    200,
  ],
])(
  'edits calories inline for %s and retains ingredient ownership of macros',
  async (name, food, calories) => {
    const user = userEvent.setup();
    renderWithProviders(
      <EditableRow initialItem={row({ key: 'food', name, servings: '2', ...food })} />,
    );
    const energy = screen.getByRole('spinbutton', { name: 'Calories for ' + name });
    expect(energy).toHaveValue(calories);
    await user.click(energy);
    fireEvent.change(energy, { target: { value: '0' } });
    expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('0 kcal');
    fireEvent.change(energy, { target: { value: '72.5' } });
    expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('72.5 kcal');
    await user.keyboard('{Escape}');
    expect(energy).toHaveValue(calories);
    await user.click(energy);
    fireEvent.change(energy, { target: { value: String(calories / 2) } });
    await user.keyboard('{Enter}');
    expect(energy).toHaveValue(calories / 2);
    await details(name);
    expect(screen.getByRole('region', { name: name + ' estimate details' })).toBeVisible();
    if (food.ingredients) {
      expect(
        screen.queryByRole('spinbutton', { name: 'Protein for ' + name }),
      ).not.toBeInTheDocument();
    } else {
      const cards = within(screen.getByRole('group', { name: name + ' share of meal macros' }));
      expect(cards.getAllByRole('spinbutton')).toHaveLength(3);
      expect(cards.getByRole('spinbutton', { name: 'Protein for ' + name })).toHaveValue(6);
      expect(cards.getByRole('spinbutton', { name: 'Carbs for ' + name })).toHaveValue(8);
      expect(cards.getByRole('spinbutton', { name: 'Fat for ' + name })).toHaveValue(2);
    }
  },
);

test('edits grams in Details and restores the original value when an edit is cancelled', async () => {
  const user = userEvent.setup();
  renderRow(row({ name: 'Pear', nutrients: { calories: '50' } }));
  await details('Pear');
  const grams = screen.getByRole('spinbutton', { name: 'Protein for Pear' });
  expect(grams).toHaveValue(null);
  await user.click(grams);
  fireEvent.change(grams, { target: { value: '0' } });
  await user.keyboard('{Enter}');
  expect(grams).toHaveValue(0);
  await user.click(grams);
  fireEvent.change(grams, { target: { value: '17' } });
  await user.keyboard('{Escape}');
  expect(grams).toHaveValue(0);
  await user.click(grams);
  await user.clear(grams);
  await user.tab();
  expect(grams).toHaveValue(null);
});

test('opens even a single serving unit as a choice and disallows custom labels', async () => {
  const user = userEvent.setup();
  renderRow(row({ servings: '3', serving_label: 'one large bowl' }));
  const unit = screen.getByRole('combobox', { name: 'Serving unit for Costco Pizza' });
  expect(unit).toHaveTextContent('large bowls');
  await user.click(unit);
  const choices = within(screen.getByRole('listbox', { name: 'Serving units for Costco Pizza' }));
  expect(choices.getAllByRole('option')).toHaveLength(1);
  expect(choices.getByRole('option', { name: 'one large bowl' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  await user.keyboard('custom{Escape}');
  expect(unit).toHaveTextContent('large bowls');
});

test('preserves unknown calories until an explicit zero is entered', async () => {
  const user = userEvent.setup();
  renderRow(row({ nutrients: { calories: null } }));
  const field = screen.getByRole('spinbutton', { name: 'Calories for Costco Pizza' });
  expect(field).toHaveValue(null);
  await user.click(field);
  await user.tab();
  expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('- kcal');
  await user.type(field, '0{Enter}');
  expect(field).toHaveValue(0);
  expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('0 kcal');
});
