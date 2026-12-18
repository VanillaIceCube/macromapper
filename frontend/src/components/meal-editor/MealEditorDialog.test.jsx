import {
  clearSession,
  getSessionVersion,
  rotateSessionTokens,
  startSession,
} from '../../services/authentication/sessionState';
import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMealFromDraft, searchFoods } from '../../services/meals/mealApiClient';
import { renderWithProviders } from '../../test-helpers/utils';
import MealEditorDialog from './MealEditorDialog';

vi.mock('../../services/meals/mealApiClient');

beforeEach(() => startSession({ access: 'access-token', refresh: 'refresh-token' }));
afterAll(() => clearSession());

test('keeps a manual draft after a failed save and reports success when retried', async () => {
  const user = userEvent.setup();
  const onSaved = vi.fn();
  searchFoods.mockResolvedValue([
    { id: 7, name: 'Apple', current_version: { id: 9, serving_label: 'one apple' } },
  ]);
  createMealFromDraft
    .mockRejectedValueOnce(new Error('Could not save right now.'))
    .mockResolvedValueOnce({ id: 21 });

  renderWithProviders(
    <MealEditorDialog
      open
      date="2026-11-23"
      meal={null}
      launchMode="add"
      onClose={vi.fn()}
      onSaved={onSaved}
    />,
  );

  const dialog = within(await screen.findByRole('dialog', { name: /Map Your Meal/ }));
  await user.click(await dialog.findByRole('button', { name: 'Add Apple to meal' }));
  const mealName = dialog.getByRole('textbox', { name: 'Meal title' });
  await user.type(mealName, 'Afternoon snack');
  const saveMeal = dialog.getByRole('button', { name: 'Save meal' });
  await user.click(saveMeal);

  expect(await dialog.findByText('Could not save right now.')).toBeVisible();
  expect(mealName).toHaveValue('Afternoon snack');
  expect(dialog.getByLabelText('Calories for Apple')).toBeVisible();
  expect(onSaved).not.toHaveBeenCalled();

  await user.click(saveMeal);

  expect(createMealFromDraft).toHaveBeenLastCalledWith(
    expect.objectContaining({
      title: 'Afternoon snack',
      entry_date: '2026-11-23',
      meal_items: [expect.objectContaining({ food_item_id: 7, food_version_id: 9 })],
    }),
  );
  expect(onSaved).toHaveBeenCalledExactlyOnceWith('Meal added.');
});

test('adding another food keeps Undo available for the last removal', async () => {
  const user = userEvent.setup();
  searchFoods.mockResolvedValue([
    { id: 7, name: 'Apple', current_version: { id: 9, serving_label: 'one apple' } },
    { id: 8, name: 'Pear', current_version: { id: 10, serving_label: 'one pear' } },
  ]);
  renderWithProviders(<MealEditorDialog open date="2026-11-23" launchMode="add" />);
  const dialog = within(await screen.findByRole('dialog', { name: 'Map Your Meal' }));
  await user.click(await dialog.findByRole('button', { name: 'Add Apple to meal' }));
  expect(dialog.getByRole('alert')).toHaveTextContent('Apple added to meal.');
  const remove = dialog.getByRole('button', { name: 'Remove Apple from meal' });
  await user.click(remove);
  expect(remove).toHaveFocus();
  expect(dialog.getByRole('alert')).toHaveTextContent('Apple removed.');
  await user.click(dialog.getByRole('button', { name: 'Add Pear to meal' }));
  expect(dialog.getByText('Pear added to meal.')).toBeVisible();
  await user.click(dialog.getByRole('button', { name: 'Undo' }));
  expect(dialog.getByRole('alert')).toHaveTextContent('Apple restored.');
  expect(dialog.getByLabelText('Calories for Apple')).toBeVisible();
  expect(dialog.getByLabelText('Calories for Pear')).toBeVisible();
  await waitFor(() => expect(remove).toHaveFocus());

  await user.click(remove);
  await user.click(dialog.getByRole('button', { name: 'Add Apple to meal' }));
  expect(dialog.queryByRole('button', { name: 'Undo' })).not.toBeInTheDocument();
  expect(dialog.getByRole('alert')).toHaveTextContent('Apple added to meal.');
});

test('preserves the open meal draft when the access token rotates', async () => {
  const user = userEvent.setup();
  searchFoods.mockResolvedValue([
    { id: 7, name: 'Apple', current_version: { id: 9, serving_label: 'one apple' } },
  ]);
  renderWithProviders(
    <MealEditorDialog
      open
      date="2026-11-23"
      launchMode="add"
      onClose={vi.fn()}
      onSaved={vi.fn()}
    />,
  );

  const dialog = within(await screen.findByRole('dialog', { name: /Map Your Meal/ }));
  await user.click(await dialog.findByRole('button', { name: 'Add Apple to meal' }));
  const mealName = dialog.getByRole('textbox', { name: 'Meal title' });
  await user.type(mealName, 'Afternoon snack');

  await act(async () => {
    rotateSessionTokens({ access: 'rotated-token' }, getSessionVersion(), 'refresh-token');
  });

  expect(mealName).toHaveValue('Afternoon snack');
  expect(dialog.getByLabelText('Calories for Apple')).toBeVisible();
});

test('reviews the same draft across phone tabs and saves the adjusted portion', async () => {
  vi.stubGlobal('matchMedia', (query) =>
    Object.assign(new EventTarget(), {
      media: query,
      matches: query.includes('max-width'),
    }),
  );
  const user = userEvent.setup();
  searchFoods.mockResolvedValue([
    {
      id: 7,
      name: 'Apple',
      current_version: {
        id: 9,
        serving_label: 'one apple',
        nutrients: [
          { key: 'calories', amount: 100 },
          { key: 'carbohydrates', amount: 25 },
          { key: 'fiber', amount: 4 },
        ],
      },
    },
  ]);
  createMealFromDraft.mockResolvedValue({});
  renderWithProviders(
    <MealEditorDialog
      open
      date="2026-11-23"
      launchMode="add"
      onClose={vi.fn()}
      onSaved={vi.fn()}
    />,
  );
  const dialog = within(await screen.findByRole('dialog', { name: 'Map Your Meal' }));
  const search = dialog.getByRole('textbox', { name: 'Search catalog' });
  await user.type(search, 'apple{Enter}');
  await user.click(await dialog.findByRole('button', { name: 'Add Apple to meal' }));
  expect(dialog.queryByRole('textbox', { name: 'Meal title' })).not.toBeInTheDocument();
  await user.click(dialog.getByRole('button', { name: 'Review meal' }));
  const draftTab = dialog.getByRole('tab', { name: 'Your meal (1)' });
  expect(draftTab).toHaveAttribute('aria-selected', 'true');
  await waitFor(() => expect(draftTab).toHaveFocus());
  const quantity = dialog.getByRole('spinbutton', { name: 'Quantity for Apple' });
  await user.clear(quantity);
  await user.type(quantity, '1.5{Enter}');
  expect(dialog.getByRole('spinbutton', { name: 'Calories for Apple' })).toHaveValue(150);
  const balance = within(dialog.getByRole('figure', { name: 'Macro Balance' }));
  expect(balance.getByRole('img')).toHaveAccessibleDescription('150 kcal');
  expect(balance.getByText('37.5 g')).toBeVisible();
  expect(
    dialog.getByRole('img', { name: 'Apple macro calorie stack: carbs 150 kcal' }),
  ).toBeVisible();
  expect(within(dialog.getByLabelText('Additional meal nutrients')).getByText('6 g')).toBeVisible();
  await user.click(dialog.getByRole('tab', { name: 'Find food' }));
  expect(search).toHaveValue('apple');
  expect(dialog.getByRole('button', { name: 'Remove Apple from meal' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await user.click(draftTab);
  const portion = within(dialog.getByRole('group', { name: 'Portion of Apple' }));
  expect(dialog.getByRole('button', { name: 'Details for Apple' })).toHaveAttribute(
    'aria-expanded',
    'false',
  );
  await user.click(portion.getByRole('button', { name: 'Remove Apple' }));
  expect(dialog.queryByLabelText('Calories for Apple')).not.toBeInTheDocument();
  expect(dialog.getByRole('alert')).toHaveTextContent('Apple removed.');
  const undo = dialog.getByRole('button', { name: 'Undo' });
  expect(undo).toHaveFocus();
  await user.keyboard('{Enter}');
  expect(dialog.getByRole('alert')).toHaveTextContent('Apple restored.');
  expect(dialog.queryByRole('button', { name: 'Undo' })).not.toBeInTheDocument();
  expect(dialog.getByLabelText('Calories for Apple')).toHaveValue(150);
  await waitFor(() =>
    expect(dialog.getByRole('button', { name: 'Details for Apple' })).toHaveFocus(),
  );
  await user.click(dialog.getByRole('button', { name: 'Save meal' }));
  expect(createMealFromDraft).toHaveBeenCalledWith(
    expect.objectContaining({
      meal_items: [expect.objectContaining({ food_item_id: 7, servings: '1.5' })],
    }),
  );
});
