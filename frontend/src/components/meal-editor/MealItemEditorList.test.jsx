import { fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { renderWithProviders } from '../../test-helpers/utils';
import {
  changeMealItemNutrient,
  changeMealItemPortion,
  changeMealItemServings,
  removeMealItemFromTree,
} from '../../domain/meal-item';
import MealItemEditorList from './MealItemEditorList';
import { mealNutrientValues } from '../../domain/nutrition';

const apple = {
  key: 'apple',
  name: 'Red apple',
  servings: '2',
  serving_unit: 'item',
  selected_portion_key: 'size:small',
  portion_options: [
    { key: 'size:small', label: 'Small', serving_multiplier: '1' },
    { key: 'size:medium', label: 'Medium', serving_multiplier: '1.2' },
    { key: 'size:large', label: 'Large', serving_multiplier: '1.5' },
  ],
  nutrients: { calories: '80' },
  components: [],
};

function EditableRow({ initialItem, others = [] }) {
  const [items, setItems] = useState([initialItem, ...others]);
  return (
    <MealItemEditorList
      items={items}
      mealTotals={mealNutrientValues(items)}
      onServings={(key, amount, item) =>
        setItems((current) => changeMealItemServings(current, key, amount, item))
      }
      onPortionChange={(key, portion) =>
        setItems((current) => changeMealItemPortion(current, key, portion))
      }
      onNutrientChange={(key, nutrient, value) =>
        setItems((current) => changeMealItemNutrient(current, key, nutrient, value))
      }
      onRemove={(key) => setItems((current) => removeMealItemFromTree(current, key))}
    />
  );
}

describe('meal item food and portion presentation', () => {
  test('keeps the apple name and count when selecting larger natural portions', async () => {
    const user = userEvent.setup();
    renderWithProviders(<EditableRow initialItem={apple} />);

    expect(screen.getByText('Red apple')).toBeVisible();
    expect(screen.getByRole('spinbutton', { name: 'Count' })).toHaveValue(2);
    expect(screen.getByRole('combobox', { name: 'Unit' })).toHaveTextContent('Small');
    expect(within(screen.getByLabelText('Red apple calories')).getByText('160')).toBeVisible();
    expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('160 kcal');

    await user.click(screen.getByRole('combobox', { name: 'Unit' }));
    await user.click(screen.getByRole('option', { name: 'Medium' }));
    expect(screen.getByRole('spinbutton', { name: 'Count' })).toHaveValue(2);
    expect(within(screen.getByLabelText('Red apple calories')).getByText('192')).toBeVisible();

    await user.click(screen.getByRole('combobox', { name: 'Unit' }));
    await user.click(screen.getByRole('option', { name: 'Large' }));
    expect(screen.getByRole('spinbutton', { name: 'Count' })).toHaveValue(2);
    expect(within(screen.getByLabelText('Red apple calories')).getByText('240')).toBeVisible();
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
          components: [
            {
              ...apple,
              name: 'Tomato',
              servings: '3',
              nutrients: { ...apple.nutrients, fiber: 2, sugar: 4, cholesterol: 0 },
            },
          ],
        }}
      />,
    );

    expect(within(screen.getByLabelText('Chilaquiles calories')).getByText('180')).toBeVisible();
    await user.click(screen.getByRole('button', { name: '1 ingredient in Chilaquiles' }));
    expect(screen.queryByLabelText('Chilaquiles calories')).not.toBeInTheDocument();
    expect(screen.queryByText('1 ingredient')).not.toBeInTheDocument();
    expect(within(screen.getByLabelText('Tomato calories')).getByText('240')).toBeVisible();
    expect(screen.getByRole('spinbutton', { name: 'Count' })).toHaveValue(3);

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
    await user.click(screen.getByRole('button', { name: 'More actions for Tomato' }));
    await user.click(screen.getByRole('menuitem', { name: 'Edit nutrition for Tomato' }));
    const ingredientCalories = screen.getByRole('spinbutton', { name: 'Calories for Tomato' });
    expect(ingredientCalories).toHaveValue(240);
    fireEvent.change(ingredientCalories, { target: { value: '200' } });
    expect(screen.getByLabelText('Total calories for Chilaquiles')).toHaveTextContent('150 kcal');
    await user.click(screen.getByRole('button', { name: 'Meal items' }));
    expect(screen.getByRole('spinbutton', { name: 'Count' })).toHaveValue(0.75);
    expect(within(screen.getByLabelText('Chilaquiles calories')).getByText('150')).toBeVisible();
  });

  test('keeps nested edits and returns to the parent after the last ingredient is removed', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <EditableRow
        initialItem={{
          key: 'wrap',
          name: 'Wrap',
          servings: '0.5',
          components: [
            {
              key: 'salsa',
              name: 'Salsa',
              servings: '1',
              components: [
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
    await user.click(screen.getByRole('button', { name: 'Increase servings of Tomato' }));
    expect(screen.getByLabelText('Total calories for Salsa')).toHaveTextContent('30 kcal');
    await user.click(screen.getByRole('button', { name: 'Wrap' }));
    expect(screen.getByLabelText('Total calories for Wrap')).toHaveTextContent('55 kcal');
    expect(screen.getByLabelText('Salsa calories')).toHaveTextContent('30 kcal');
    await user.click(screen.getByRole('button', { name: 'Show details for Salsa' }));
    expect(screen.getByLabelText('Salsa macro quantities')).toHaveTextContent('0.75 g');
    await user.click(screen.getByRole('button', { name: 'Meal items' }));
    expect(screen.getByLabelText('Wrap calories')).toHaveTextContent('55 kcal');
    await user.click(screen.getByRole('button', { name: '2 ingredients in Wrap' }));
    await user.click(screen.getByRole('button', { name: '1 ingredient in Salsa' }));
    await user.click(screen.getByRole('button', { name: 'More actions for Tomato' }));
    await user.click(screen.getByRole('menuitem', { name: 'remove Tomato' }));
    expect(screen.getByRole('heading', { name: 'Wrap' })).toBeVisible();
    expect(screen.getByLabelText('Total calories for Wrap')).toHaveTextContent('40 kcal');
    expect(screen.getByRole('list', { name: 'Ingredients in Wrap' })).toHaveTextContent('Tortilla');
    expect(screen.queryByRole('button', { name: '1 ingredient in Salsa' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'More actions for Salsa' }));
    await user.click(screen.getByRole('menuitem', { name: 'remove Salsa' }));
    await user.click(screen.getByRole('button', { name: 'Meal items' }));
    expect(screen.getByLabelText('Wrap calories')).toHaveTextContent('40 kcal');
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
  components: [],
  ...overrides,
});

const renderRow = (item) => renderWithProviders(<EditableRow initialItem={item} />);

async function details(name) {
  await userEvent.click(screen.getByRole('button', { name: `More actions for ${name}` }));
  await userEvent.click(
    screen.getByRole('menuitem', { name: `Show estimate details for ${name}` }),
  );
}

test('explains official parent, AI components, nutrient coverage and confidence with linked evidence', async () => {
  renderRow(
    row({
      evidence: {
        status: 'source_backed_ai_components',
        research_status: 'found',
        confidence: { model: 0.98, evidence: null, combined: 0.5 },
        nutrients: {
          calories: { status: 'official_verified' },
          sugar: { status: 'ai_estimate' },
        },
      },
      sources: [
        { title: 'Costco nutrition', url: 'https://www.costco.com/nutrition', is_official: true },
      ],
      components: [
        row({ key: 'crust', name: 'Crust', source_kind: 'ai_estimate', confidence_score: '.5' }),
      ],
    }),
  );
  await details('Costco Pizza');
  expect(screen.getByText('Official parent; AI components')).toBeVisible();
  expect(screen.getByText('Official source for parent; components estimated by AI.')).toBeVisible();
  expect(screen.getByText('calories: Official source verified')).toBeVisible();
  expect(screen.getByText('sugar: Estimated; not source verified')).toBeVisible();
  expect(screen.getByText(/Combined confidence: 50%/)).toBeVisible();
  expect(screen.getByRole('link', { name: 'Costco nutrition' })).toHaveAttribute(
    'href',
    'https://www.costco.com/nutrition',
  );
  await userEvent.click(screen.getByRole('button', { name: '1 ingredient in Costco Pizza' }));
  await details('Crust');
  expect(screen.getByText('AI Estimate')).toBeVisible();
});

test.each([
  ['no_source_found', 'No matching nutrition source found'],
  ['failed', 'Nutrition source retrieval failed'],
])('shows %s research warning', async (status, message) => {
  renderRow(
    row({
      evidence: { status: 'ai_estimate', research_status: status },
      source_kind: 'ai_estimate',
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
  renderRow(row({ evidence: { status: 'legacy_unverified', research_status: 'not_recorded' } }));
  await details('Costco Pizza');
  expect(screen.getByText('Legacy official; evidence unrecorded')).toBeVisible();
  expect(screen.queryByText('Official / Verified')).not.toBeInTheDocument();
});

test('clears prior model and combined confidence after editing nutrition', async () => {
  const item = row({
    evidence: {
      status: 'official_verified',
      confidence: { model: 0.98, evidence: null, combined: 0.5 },
    },
  });
  const edited = changeMealItemNutrient([item], item.key, 'calories', '600')[0];
  renderRow(edited);
  await details('Costco Pizza');
  expect(edited.evidence.confidence).toEqual({ model: null, evidence: null, combined: null });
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
  expect(screen.getByLabelText('Yogurt calories')).toHaveTextContent('100 kcal');
  expect(screen.queryByLabelText(/of meal calories$/)).not.toBeInTheDocument();
  const toggle = screen.getByRole('button', { name: 'Show macro breakdown for Yogurt' });
  toggle.focus();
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
  );
  fireEvent.change(count, { target: { value: '4' } });
  expect(screen.getByLabelText('Yogurt calories')).toHaveTextContent('400 kcal');
  expect(bar('Yogurt')).toHaveStyle({ width: '100%' });
  expect(bar('Oats')).toHaveStyle({ width: '50%' });
  expect(details.getByText('80%')).toBeVisible();
  expect(details.getByText('50%')).toBeVisible();
  expect(details.getAllByText('40 g')).toHaveLength(2);
  expect(extra.getByText('2 g')).toBeVisible();
  expect(extra.getByText('13 g')).toBeVisible();
  expect(extra.getByText('28 mg')).toBeVisible();
  expect(toggle).toHaveAttribute('aria-expanded', 'true');
});

test.each([
  ['Snack', { nutrients: { calories: '50', protein: '3', carbohydrates: '4', fat: '1' } }, 100, 4],
  [
    'Recipe',
    {
      components: [
        row({ nutrients: { calories: '100', protein: '3', carbohydrates: '4', fat: '1' } }),
      ],
    },
    200,
    1,
  ],
])(
  'edits the consumed quantities for %s and preserves composite nutrient ownership',
  async (name, food, calories, count) => {
    const user = userEvent.setup();
    renderWithProviders(
      <EditableRow initialItem={row({ key: 'food', name, servings: '2', ...food })} />,
    );
    await user.click(screen.getByRole('button', { name: `More actions for ${name}` }));
    await user.click(screen.getByRole('menuitem', { name: `Edit nutrition for ${name}` }));
    const cards = within(screen.getByLabelText(`${name} macro values`));
    expect(cards.getAllByRole('spinbutton')).toHaveLength(count);
    expect(cards.getByRole('spinbutton', { name: `Calories for ${name}` })).toHaveValue(calories);
    if (count === 4) {
      expect(cards.getByRole('spinbutton', { name: `Protein for ${name}` })).toHaveValue(6);
      expect(cards.getByRole('spinbutton', { name: `Carbs for ${name}` })).toHaveValue(8);
      expect(cards.getByRole('spinbutton', { name: `Fat for ${name}` })).toHaveValue(2);
    } else {
      expect(cards.getByText('6')).toBeVisible();
      expect(cards.getByText('8')).toBeVisible();
      expect(cards.getByText('2')).toBeVisible();
    }
  },
);
