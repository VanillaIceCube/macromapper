import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import CatalogFoodCard from './CatalogFoodCard';

const food = {
  id: 15,
  name: 'Orchard pear',
  visibility: 'public',
  current_version: {
    serving_label: 'one pear',
    holistic_provenance: 'internal_ai_estimate',
    confidence_score: '0.85',
    sources: [{ title: 'Nutrition reference', url: 'https://example.com/nutrition' }],
  },
};

test('adds a food from its row and opens its serving and source details', async () => {
  const user = userEvent.setup();
  const onToggleFood = vi.fn();
  const onToggleDetails = vi.fn();
  renderWithProviders(
    <ul>
      <CatalogFoodCard
        food={food}
        detailsOpen={false}
        onToggleFood={onToggleFood}
        onToggleDetails={onToggleDetails}
      />
    </ul>,
  );

  expect(screen.getByText('one pear')).toBeVisible();
  const details = screen.getByRole('button', { name: 'Show catalog details for Orchard pear' });
  expect(details).toHaveAttribute('aria-expanded', 'false');
  expect(
    screen.queryByRole('region', { name: 'Orchard pear catalog details' }),
  ).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Add Orchard pear to meal' }));
  await user.click(details);
  expect(onToggleFood).toHaveBeenCalledExactlyOnceWith(food);
  expect(onToggleDetails).toHaveBeenCalledExactlyOnceWith(food.id);
});

test.each([
  ['0.85', '85% Confidence'],
  ['0', '0% Confidence'],
  ['unavailable', null],
])('shows the selected food and its recorded confidence (%s)', (score, expectedLabel) => {
  renderWithProviders(
    <ul>
      <CatalogFoodCard
        food={{ ...food, current_version: { ...food.current_version, confidence_score: score } }}
        disabled
        selected
        detailsOpen
        onToggleFood={vi.fn()}
        onToggleDetails={vi.fn()}
      />
    </ul>,
  );
  const remove = screen.getByRole('button', { name: 'Remove Orchard pear from meal' });
  expect(remove).toHaveAttribute('aria-pressed', 'true');
  expect(remove).toBeDisabled();
  expect(
    screen.getByRole('button', { name: 'Hide catalog details for Orchard pear' }),
  ).toHaveAttribute('aria-expanded', 'true');
  expect(screen.getByRole('region', { name: 'Orchard pear catalog details' })).toBeVisible();
  expect(screen.getByText('Public')).toBeVisible();
  if (expectedLabel) expect(screen.getByText(expectedLabel)).toBeVisible();
  else expect(screen.queryByText(/% Confidence/)).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Nutrition reference' })).toHaveAttribute(
    'href',
    food.current_version.sources[0].url,
  );
});
