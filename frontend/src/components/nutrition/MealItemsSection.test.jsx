import { screen, within } from '@testing-library/react';
import { renderWithProviders } from '../../test-helpers/utils';
import MealItemsSection from './MealItemsSection';

test('groups each meal’s contents under its heading and keeps the divider decorative', () => {
  renderWithProviders(
    <>
      <MealItemsSection>No meal items yet</MealItemsSection>
      <MealItemsSection label="Meal items for Breakfast">
        <ul>
          <li>Rolled oats</li>
        </ul>
      </MealItemsSection>
    </>,
  );

  const draft = screen.getByRole('region', { name: 'Meal Items' });
  expect(draft).toHaveTextContent('No meal items yet');
  const breakfast = within(screen.getByRole('region', { name: 'Meal items for Breakfast' }));
  expect(breakfast.getByRole('heading', { level: 4, name: 'Meal items' })).toBeVisible();
  expect(breakfast.getByRole('listitem')).toHaveTextContent('Rolled oats');
  expect(breakfast.queryByRole('separator')).not.toBeInTheDocument();
});
