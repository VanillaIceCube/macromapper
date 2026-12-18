import { screen, within } from '@testing-library/react';
import { renderWithProviders } from '../../test-helpers/utils';
import NutritionSourceDetails from './NutritionSourceDetails';

test('distinguishes an unscored meal from a zero-confidence food and links its recorded sources', () => {
  renderWithProviders(
    <>
      <NutritionSourceDetails
        label="Meal source details"
        provenanceLabel="Direct entry"
        confidence={null}
      />
      <NutritionSourceDetails
        label="Yogurt source details"
        provenanceLabel="User Entered"
        producer="Dairy kitchen"
        confidence="0"
        sources={[
          { title: 'Product label', url: 'https://example.com/label', is_official: true },
          { title: 'Serving reference', url: 'https://example.com/portion' },
        ]}
      />
    </>,
  );
  const meal = within(screen.getByLabelText('Meal source details'));
  expect(meal.getByText('Not scored')).toBeVisible();
  expect(meal.queryByRole('link')).not.toBeInTheDocument();
  const food = within(screen.getByLabelText('Yogurt source details'));
  expect(food.getByText('0%')).toBeVisible();
  expect(food.getByText('Producer')).toBeVisible();
  expect(food.getByText('Dairy kitchen')).toBeVisible();
  expect(food.getByRole('link', { name: 'Product label' })).toHaveAttribute(
    'href',
    'https://example.com/label',
  );
  expect(food.getByRole('link', { name: 'Serving reference' })).toHaveAttribute(
    'href',
    'https://example.com/portion',
  );
});
