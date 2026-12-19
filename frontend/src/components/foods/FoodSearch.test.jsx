import { fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { searchFoods } from '../../services/meals/mealApiClient';
import { renderWithProviders } from '../../test-helpers/utils';
import { IngredientSearch, SimilarFoods } from './FoodSearch';

vi.mock('../../services/meals/mealApiClient');

const garlic = {
  id: 1,
  name: 'Garlic',
  visibility: 'public',
  current_version: { serving_label: '1 clove', nutrients: [{ key: 'calories', amount: '5' }] },
};

beforeEach(() => {
  searchFoods.mockReset();
  searchFoods.mockResolvedValue([]);
});

test('retries the same ingredient query and excludes duplicates and foods without a version', async () => {
  const user = userEvent.setup();
  const pick = vi.fn();
  searchFoods
    .mockRejectedValueOnce(new Error('Offline'))
    .mockResolvedValue([
      garlic,
      { ...garlic, id: 2, name: 'Garlic powder' },
      { ...garlic, id: 3, current_version: null },
    ]);
  renderWithProviders(<IngredientSearch ingredients={[{ food: { id: 2 } }]} onPick={pick} />);
  const input = screen.getByRole('combobox');
  fireEvent.change(input, { target: { value: 'Garlic' } });
  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent('Could not find ingredients.');
  await user.click(within(alert).getByRole('button', { name: 'Retry' }));
  expect(input).toHaveValue('Garlic');
  await user.click(input);
  const option = await screen.findByRole('option', { name: /Garlic.*1 clove.*5 kcal.*Public/ });
  expect(screen.getAllByRole('option')).toHaveLength(1);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(searchFoods).toHaveBeenLastCalledWith('Garlic', expect.any(Object));
  await user.click(option);
  expect(pick).toHaveBeenCalledWith(garlic);
});

test('allows a new draft only when there is room for another level', async () => {
  const user = userEvent.setup();
  const create = vi.fn();
  const { rerender } = renderWithProviders(<IngredientSearch ingredients={[]} onCreate={create} />);
  fireEvent.change(screen.getByRole('combobox'), { target: { value: '  Herb oil  ' } });
  await user.click(screen.getByRole('button', { name: 'Create ingredient' }));
  expect(create).toHaveBeenCalledWith('Herb oil');
  rerender(<IngredientSearch ingredients={[]} />);
  expect(screen.queryByRole('button', { name: 'Create ingredient' })).not.toBeInTheDocument();
  expect(screen.getByText(/choose an existing food/)).toBeVisible();
});

test('limits similar foods to the selected visibility and offers reuse after a failed lookup', async () => {
  const user = userEvent.setup();
  const use = vi.fn();
  const match = { ...garlic, visibility: 'private' };
  searchFoods.mockRejectedValueOnce(new Error('Offline')).mockResolvedValue([match]);
  renderWithProviders(<SimilarFoods food={match} onUse={use} />);
  expect(screen.getByRole('status')).toHaveTextContent('Checking the catalog');
  await user.click(await screen.findByRole('button', { name: 'Retry' }));
  await user.click(await screen.findByRole('button', { name: 'Add Garlic instead' }));
  expect(searchFoods).toHaveBeenLastCalledWith(
    'Garlic',
    expect.objectContaining({ visibility: 'private' }),
  );
  expect(use).toHaveBeenCalledWith(match, true);
});
