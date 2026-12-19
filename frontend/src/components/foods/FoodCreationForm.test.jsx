import { fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { clearSession, startSession } from '../../services/authentication/sessionState';
import {
  createFood,
  createMealFromDraft,
  createMealProposal,
  searchFoods,
  updateMealProposal,
  acceptMealProposal,
} from '../../services/meals/mealApiClient';
import { renderWithProviders } from '../../test-helpers/utils';
import MealEditorDialog from '../meal-editor/MealEditorDialog';

vi.mock('../../services/meals/mealApiClient');

const apple = {
  id: 7,
  name: 'Apple',
  visibility: 'public',
  current_version: {
    id: 9,
    serving_label: 'one apple',
    nutrients: [{ key: 'calories', amount: '85' }],
  },
};
const oats = {
  id: 31,
  name: 'Oats',
  visibility: 'public',
  current_version: { id: 45 },
  submitted_version: {
    id: 46,
    serving_quantity: '50',
    serving_unit: 'g',
    serving_label: 'Half cup',
    nutrients: [{ key: 'calories', amount: '180' }],
  },
};
const click = (user, name) => user.click(screen.getByRole('button', { name }));
const fill = (label, value) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

beforeEach(() => {
  vi.resetAllMocks();
  startSession({ access: 'access-token', refresh: 'refresh-token' });
  searchFoods.mockResolvedValue([]);
});
afterAll(() => clearSession());

test('keeps an ingredient draft inside its parent through privacy review, failure and retry', async () => {
  const user = userEvent.setup();
  createFood
    .mockRejectedValueOnce(new Error('Could not save the bowl.'))
    .mockResolvedValueOnce({ ...oats, name: 'Bowl', visibility: 'private' });
  renderWithProviders(
    <MealEditorDialog open date="2026-11-23" launchMode="add" onSaved={vi.fn()} />,
  );
  fill('Meal title', 'Lunch');
  await click(user, 'Create food');
  fill('Food name', 'Bowl');
  await click(user, 'Add ingredient');
  fill('Find an ingredient', 'Lime rice');
  await click(user, 'Create ingredient');
  expect(screen.getByLabelText('Food name')).toHaveValue('Lime rice');
  fill('Calories', '210');
  await click(user, 'Private');
  await click(user, 'Done');
  expect(screen.getByLabelText('Food name')).toHaveValue('Bowl');
  fill('Servings of Lime rice', '0.5');
  await click(user, 'Review foods');
  expect(screen.getByText(/Replace private ingredients/)).toBeVisible();
  await click(user, 'Private');
  await click(user, 'Review foods');
  expect(createFood).not.toHaveBeenCalled();
  const rice = screen.getByRole('group', { name: 'Review Lime rice' });
  expect(within(rice).getByRole('button', { name: 'Private' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await click(user, 'Save 2 privately & add to meal');
  expect(await screen.findByText('Could not save the bowl.')).toBeVisible();
  const request = createFood.mock.calls[0][0];
  expect(request.definition.nutrients.calories).toBe('105');
  expect(request.definition.ingredients).toEqual([
    {
      servings: '0.5',
      position: 0,
      new_food: expect.objectContaining({ name: 'Lime rice', visibility: 'private' }),
    },
  ]);
  await click(user, 'Save 2 privately & add to meal');
  expect(await screen.findByLabelText('Calories for Bowl')).toBeVisible();
  expect(screen.queryByLabelText('Calories for Lime rice')).not.toBeInTheDocument();
  expect(screen.getByLabelText('Meal title')).toHaveValue('Lunch');
  expect(createMealFromDraft).not.toHaveBeenCalled();
});

test('reviews structured fields and adds the submitted version without losing edits on retry', async () => {
  const user = userEvent.setup();
  searchFoods.mockResolvedValueOnce([apple]);
  createFood.mockRejectedValueOnce(new Error('Check your serving.')).mockResolvedValueOnce(oats);
  createMealFromDraft.mockResolvedValue({ id: 21 });
  renderWithProviders(
    <MealEditorDialog open date="2026-11-23" launchMode="add" onSaved={vi.fn()} />,
  );
  await user.click(await screen.findByRole('button', { name: 'Add Apple to meal' }));
  fill('Meal title', 'Breakfast');
  fill('Calories for Apple', '100');
  await click(user, 'Create food');
  expect(screen.getByRole('button', { name: 'Public' })).toHaveAttribute('aria-pressed', 'true');
  await click(user, 'Private');
  fill('Origin', 'branded');
  expect(screen.queryByRole('button', { name: 'Private' })).not.toBeInTheDocument();
  fill('Food name', 'Oats');
  fill('Quantity', '0');
  await click(user, 'Review food');
  expect(screen.getByText('Enter the brand name.')).toBeVisible();
  expect(screen.getByText('More than 0')).toBeVisible();
  fill('Producer', 'Mill');
  fill('Product code (optional)', '003');
  fill('Quantity', '50');
  fill('Unit', 'g');
  fill('Serving label', 'Half cup');
  fill('Calories', '180');
  await click(user, 'Review food');
  expect(createFood).not.toHaveBeenCalled();
  await click(user, 'Publish & add');
  expect(await screen.findByText('Check your serving.')).toBeVisible();
  expect(createFood).toHaveBeenCalledWith({
    name: 'Oats',
    origin: 'branded',
    product_code: '003',
    producer: 'Mill',
    visibility: 'public',
    definition: {
      serving_quantity: '50',
      serving_unit: 'g',
      serving_label: 'Half cup',
      nutrients: { calories: '180' },
      ingredients: [],
      holistic_provenance: 'community_estimate',
    },
  });
  await click(user, 'Publish & add');
  expect(await screen.findByLabelText('Calories for Oats')).toHaveValue(180);
  expect(screen.getByLabelText('Calories for Apple')).toHaveValue(100);
  expect(createMealFromDraft).not.toHaveBeenCalled();
  await click(user, 'Save meal');
  expect(createMealFromDraft).toHaveBeenCalledWith(
    expect.objectContaining({
      title: 'Breakfast',
      meal_items: [
        expect.objectContaining({ food_item_id: 7 }),
        expect.objectContaining({ food_item_id: 31, food_version_id: 46 }),
      ],
    }),
  );
});

test('adds a food during AI review and keeps the estimate until the meal is saved', async () => {
  const user = userEvent.setup();
  createMealProposal.mockResolvedValue({
    id: 30,
    title: 'Fruit',
    entry_date: '2026-11-23',
    meal_items: [{ key: 'pear', name: 'Pear', servings: '1', nutrients: { calories: '90' } }],
  });
  createFood.mockResolvedValue(oats);
  renderWithProviders(
    <MealEditorDialog open date="2026-11-23" launchMode="estimate" onSaved={vi.fn()} />,
  );
  fill('Describe what you ate', 'Pear');
  await click(user, 'Create estimate');
  await user.click(await screen.findByRole('button', { name: 'Create food' }));
  fill('Food name', 'Oats');
  fill('Calories', '180');
  await click(user, 'Review food');
  await click(user, 'Publish & add');
  expect(await screen.findByLabelText('Calories for Oats')).toBeVisible();
  expect(screen.getByLabelText('Calories for Pear')).toBeVisible();
  expect(acceptMealProposal).not.toHaveBeenCalled();
  await click(user, 'Save meal');
  expect(updateMealProposal).toHaveBeenCalledWith(
    30,
    expect.objectContaining({
      title: 'Fruit',
      meal_items: [
        expect.objectContaining({ name: 'Pear' }),
        expect.objectContaining({ food_version_id: 46 }),
      ],
    }),
  );
});
