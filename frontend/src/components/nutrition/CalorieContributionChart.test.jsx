import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import CalorieContributionChart from './CalorieContributionChart';

describe('CalorieContributionChart', () => {
  test('scales slim bars to the largest meal and labels each with its share of the day', () => {
    renderWithProviders(
      <CalorieContributionChart
        slim
        title="Calories by meal"
        contributions={[
          {
            key: 'bowl',
            name: 'Grain bowl',
            calories: 720,
            protein: 35,
            carbohydrates: 89,
            fat: 23,
          },
          { key: 'rice', name: 'Rice', calories: 485, protein: 0, carbohydrates: 80, fat: null },
          { key: 'fruit', name: 'Fruit', calories: 234 },
          { key: 'tea', name: 'Tea', calories: 1 },
        ]}
      />,
    );

    const [bowl, rice, , tea] = screen.getAllByRole('listitem').map((row) => within(row));
    expect(bowl.getByText('720 kcal')).toBeVisible();
    expect(bowl.getByText('50%')).toBeVisible();
    const track = bowl.getByRole('img', { name: /protein 140 kcal, carbs 356 kcal, fat 207 kcal/ });
    expect(track).toHaveStyle({ height: '5px' });
    expect(track.firstElementChild).toHaveStyle({ width: '100%' });
    expect(tea.getByText('<1%')).toBeVisible();
    const teaFill = tea.getByRole('img').firstElementChild;
    expect(parseFloat(getComputedStyle(teaFill).width)).toBeCloseTo(100 / 720);

    expect(rice.getByText('34%')).toBeVisible();
    const riceFill = rice.getByRole('img').firstElementChild;
    expect(parseFloat(getComputedStyle(riceFill).width)).toBeCloseTo((485 / 720) * 100);
  });

  test.each([
    [100, '100%', '50%'],
    [0, '0%', '0%'],
  ])('handles equal %i kcal meals on the slim bar scale', (calories, expectedWidth, share) => {
    renderWithProviders(
      <CalorieContributionChart
        slim
        title="Calories by meal"
        contributions={['Breakfast', 'Lunch'].map((name) => ({ key: name, name, calories }))}
      />,
    );
    for (const item of screen.getAllByRole('listitem')) {
      const row = within(item);
      expect(row.getByText(share)).toBeVisible();
      expect(row.getByRole('img').firstElementChild).toHaveStyle({
        width: expectedWidth,
      });
    }
  });

  test.each([
    ['desktop', false],
    ['phone', true],
  ])('shows every saved meal on %s, including meals with the same name', async (_layout, slim) => {
    const user = userEvent.setup();
    const meals = [
      ['Late snack', 50],
      ['Breakfast', 600],
      ['Lunch', 450],
      ['Snack', 100],
      ['Dinner', 500],
      ['Snack', 200],
      ['Supper', 300],
    ];
    renderWithProviders(
      <CalorieContributionChart
        title="Calories by meal"
        chartAriaLabel="Meal calorie chart"
        slim={slim}
        contributions={meals.map(([name, calories], key) => ({
          key,
          name,
          calories,
          protein: calories / 4,
        }))}
      />,
    );

    const chart = screen.getByRole(slim ? 'list' : 'table', { name: 'Meal calorie chart' });
    const rows = slim
      ? within(chart).getAllByRole('listitem')
      : within(chart).getAllByRole('row').slice(1);
    expect(rows).toHaveLength(meals.length);
    const expected = [meals[1], meals[4], meals[2], meals[6], meals[5], meals[3], meals[0]];
    rows.forEach((row, i) => {
      const [name, calories] = expected[i];
      expect(within(row).getByText(name)).toBeVisible();
      expect(within(row).getByText(`${calories} kcal`)).toBeVisible();
    });

    const largest = within(rows[0]);
    const unit = slim ? 'kcal' : 'kilocalories';
    const bar = largest.getByRole('img', {
      name: `Breakfast macro calorie stack: protein 600 ${unit}`,
    });
    expect(bar.firstElementChild).toHaveStyle({ width: '100%' });
    expect(largest.getByText('27%')).toBeVisible();
    const smallest = within(rows.at(-1));
    expect(smallest.getByText('2%')).toBeVisible();
    expect(
      parseFloat(getComputedStyle(smallest.getByRole('img').firstElementChild).width),
    ).toBeCloseTo((100 * 50) / 600);
    await user.click(smallest.getByRole('img'));
    expect(chart.querySelector('details, button, [aria-expanded]')).toBeNull();
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });

  test('shows the empty state when there are no meals', () => {
    renderWithProviders(
      <CalorieContributionChart
        contributions={[]}
        title="Calories by meal"
        emptyText="No calorie contribution data."
      />,
    );

    const figure = screen.getByRole('figure', { name: 'Calories by meal' });
    expect(within(figure).getByText('No calorie contribution data.')).toBeInTheDocument();
  });
});
