import { fireEvent, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { clearSession, startSession } from '../../services/authentication/sessionState';
import { createFood, searchFoods } from '../../services/meals/mealApiClient';
import { renderWithProviders } from '../../test-helpers/utils';
import MyFoodsPage from './MyFoodsPage';

vi.mock('../../services/meals/mealApiClient');

const click = (user, name) => user.click(screen.getByRole('button', { name }));
const fill = (label, value) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

beforeEach(() => {
  vi.resetAllMocks();
  startSession({ access: 'access-token', refresh: 'refresh-token' });
  searchFoods.mockResolvedValue([]);
});
afterAll(() => clearSession());

test('My Foods resumes a cancelled draft and keeps a private byline out of the request', async () => {
  const user = userEvent.setup();
  createFood.mockResolvedValue({ name: 'Oats', visibility: 'private' });
  renderWithProviders(<MyFoodsPage />);
  await click(user, 'Create food');
  fill('Food name', 'Oats');
  fill('Producer (optional)', 'Secret');
  fill('Calories', '0');
  await click(user, 'Private');
  await click(user, 'Cancel');
  expect(createFood).not.toHaveBeenCalled();
  await click(user, 'Create food');
  expect(screen.getByLabelText('Food name')).toHaveValue('Oats');
  expect(screen.getByRole('button', { name: 'Private' })).toHaveAttribute('aria-pressed', 'true');
  await click(user, 'Review food');
  await click(user, 'Save privately');
  expect(await screen.findByText('Oats saved · Private')).toBeVisible();
  expect(createFood).toHaveBeenCalledWith(
    expect.objectContaining({
      origin: 'homemade',
      visibility: 'private',
      producer: '',
      definition: expect.objectContaining({
        holistic_provenance: 'user_entered',
        nutrients: { calories: '0' },
      }),
    }),
  );
  expect(searchFoods).toHaveBeenLastCalledWith('', expect.objectContaining({ mine: true }));
  await click(user, 'Create food');
  expect(screen.getByLabelText('Food name')).toHaveValue('');
  expect(screen.getByRole('button', { name: 'Public' })).toHaveAttribute('aria-pressed', 'true');
});

test('explains a public match that did not create a contribution in My Foods', async () => {
  const user = userEvent.setup();
  createFood.mockResolvedValue({ name: 'Apple', visibility: 'public', in_my_foods: false });
  renderWithProviders(<MyFoodsPage />);
  await click(user, 'Create food');
  fill('Food name', 'Apple');
  fill('Calories', '85');
  await click(user, 'Review food');
  await click(user, 'Publish food');
  expect(await screen.findByText(/Apple already matches a public version/)).toBeVisible();
  expect(screen.queryByText(/Apple saved/)).not.toBeInTheDocument();
});
