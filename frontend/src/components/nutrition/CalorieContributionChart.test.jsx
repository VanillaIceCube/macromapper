import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import CalorieContributionChart from './CalorieContributionChart';

describe('CalorieContributionChart', () => {
  test('scales slim bars to the largest meal and labels each with its share of the day', () => {
    renderWithProviders(
      <CalorieContributionChart
        variant="slim"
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
        variant="slim"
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

  test('shows grouped calories in static slim rows', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <CalorieContributionChart
        variant="slim"
        title="Calories by meal"
        otherLabel={(count) => `Other meals (${count})`}
        contributions={[600, 500, 400, 300, 100, 200].map((calories, i) => ({
          key: i,
          name: `Meal ${i + 1}`,
          calories,
          protein: calories / 4,
        }))}
      />,
    );

    const figure = screen.getByRole('figure', { name: 'Calories by meal' });
    const grouped = screen.getByText('Other meals (2)').closest('li');
    expect(within(grouped).getByText('300 kcal')).toBeVisible();
    await user.click(within(grouped).getByRole('img'));
    expect(figure.querySelector('details, button, [aria-expanded]')).toBeNull();
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });

  test('renders, summarizes, and explains a reusable calories-by-x chart on hover only for Other (...)', async () => {
    const user = userEvent.setup();
    const contributions = [600, 500, 400, 300, 100, 200].map((calories, index) => ({
      key: `meal-${index}`,
      name: `Meal ${index}`,
      calories,
      protein: calories / 4,
      carbohydrates: null,
      fat: null,
    }));
    renderWithProviders(
      <CalorieContributionChart
        contributions={contributions}
        title="Calories by meal"
        chartAriaLabel="Meal calorie chart"
        emptyText="No meals."
        variant="dashboard"
        otherKey="other-meals"
        otherLabel={(count) => `Other meals (${count})`}
      />,
    );

    const figure = screen.getByRole('figure', { name: 'Calories by meal' });
    expect(within(figure).getByText('Other meals (2)')).toBeInTheDocument();
    const table = within(figure).getByRole('table', { name: 'Meal calorie chart' });
    expect(within(table).getByRole('columnheader', { name: 'Daily share' })).toBeVisible();
    expect(within(table).getAllByRole('row')).toHaveLength(6);
    expect(
      within(figure).getByRole('img', {
        name: 'Meal 0 macro calorie stack: protein 600 kilocalories',
      }),
    ).toBeVisible();

    // Normal meal-item bar should NOT display a tooltip
    const largest = within(table).getByRole('row', { name: /^Meal 0 / });
    expect(within(largest).getByRole('cell', { name: '600 kcal' })).toBeVisible();
    expect(within(largest).getByRole('cell', { name: '29%' })).toBeVisible();
    const normalItemBar = within(largest).getByRole('img');
    expect(normalItemBar.firstElementChild).toHaveStyle({ width: '100%' });
    await user.hover(normalItemBar);
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();

    // Hovering Other (...) bar should NOT show a tooltip
    const otherBar = within(figure).getByRole('img', {
      name: 'Other meals (2) macro calorie stack: protein 300 kilocalories',
    });
    expect(otherBar.firstElementChild).toHaveStyle({ width: '50%' });
    await user.click(otherBar);
    expect(figure.querySelector('details, button, [aria-expanded]')).toBeNull();
    await user.hover(otherBar);
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();

    // Hovering directly over the Other (...) text label displays a tooltip listing grouped items descending by calories
    const otherLabel = within(figure).getByText('Other meals (2)');
    await user.hover(otherLabel);

    const tooltip = await screen.findByRole('tooltip');
    expect(within(tooltip).getByText('Meal 5')).toBeInTheDocument();
    expect(within(tooltip).getByText('200 kcal')).toBeInTheDocument();
    expect(within(tooltip).getByText('Meal 4')).toBeInTheDocument();
    expect(within(tooltip).getByText('100 kcal')).toBeInTheDocument();

    // Moving off Other (...) dismisses tooltip
    await user.unhover(otherLabel);
    await waitFor(() => {
      expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    });
  });

  test('does not show tooltips when no items are grouped into Other', async () => {
    const user = userEvent.setup();
    const contributions = [600, 500, 400].map((calories, index) => ({
      key: `meal-${index}`,
      name: `Meal ${index}`,
      calories,
      protein: calories / 4,
    }));
    renderWithProviders(
      <CalorieContributionChart
        contributions={contributions}
        title="Calories by meal"
        chartAriaLabel="Meal calorie chart"
        emptyText="No meals."
        variant="dashboard"
        otherKey="other-meals"
        otherLabel={(count) => `Other meals (${count})`}
      />,
    );

    const figure = screen.getByRole('figure', { name: 'Calories by meal' });
    const normalItem = within(figure).getByRole('row', { name: /^Meal 0 / });
    expect(within(normalItem).getByRole('cell', { name: '40%' })).toBeVisible();
    const normalItemBar = within(normalItem).getByRole('img');
    await user.hover(normalItemBar);
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });

  test('handles componentNames fallback when groupedItems is not provided', async () => {
    const user = userEvent.setup();
    const contributions = [
      { key: 'item-1', name: 'Item 1', calories: 500 },
      {
        key: 'other-items',
        name: 'Other (2)',
        isOther: true,
        componentNames: ['Fallback Item A', 'Fallback Item B'],
        calories: 200,
      },
    ];
    renderWithProviders(
      <CalorieContributionChart
        contributions={contributions}
        title="Calories by Meal Item"
        chartAriaLabel="Meal item calorie chart"
        otherKey="other-items"
      />,
    );

    const figure = screen.getByRole('figure', { name: 'Calories by Meal Item' });
    const otherLabel = within(figure).getByText('Other (2)');
    await user.hover(otherLabel);

    const tooltip = await screen.findByRole('tooltip');
    expect(within(tooltip).getByText('Fallback Item A')).toBeInTheDocument();
    expect(within(tooltip).getByText('Fallback Item B')).toBeInTheDocument();
    expect(within(tooltip).queryByText(/kcal/)).not.toBeInTheDocument();
  });

  test('renders empty state safely when contributions are empty or zero', () => {
    renderWithProviders(
      <CalorieContributionChart
        contributions={[]}
        title="Calories by Meal Item"
        emptyText="No calorie contribution data."
      />,
    );

    const figure = screen.getByRole('figure', { name: 'Calories by Meal Item' });
    expect(within(figure).getByText('No calorie contribution data.')).toBeInTheDocument();
  });
});
