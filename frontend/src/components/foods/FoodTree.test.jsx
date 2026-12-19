import { act, screen, within } from '@testing-library/react';
import { clearSession, startSession } from '../../services/authentication/sessionState';
import { createFood, searchFoods } from '../../services/meals/mealApiClient';
import { renderWithProviders } from '../../test-helpers/utils';
import MealEditorDialog from '../meal-editor/MealEditorDialog';

vi.mock('../../services/meals/mealApiClient');

describe.runIf(import.meta.env.MODE === 'phone')('food tree layout', () => {
  afterEach(() =>
    act(() => {
      clearSession();
    }),
  );

  test.each([320, 390, 1280])(
    'navigates three levels, edits portions and reviews privacy at %i px',
    async (width) => {
      const { page, userEvent: user } = await import('vitest/browser');
      await page.viewport(width, 844);
      startSession({ access: 'demo-access', refresh: 'demo-refresh' });
      searchFoods.mockResolvedValue([]);
      renderWithProviders(<MealEditorDialog open date="2026-12-18" launchMode="add" />);
      const button = (name) => screen.getByRole('button', { name });
      await screen.findByText(/No recent foods/);
      const press = (el) =>
        act(async () => {
          await user.click(el);
        });
      const click = (name) => press(button(name));
      const fill = (name, value) =>
        act(async () => {
          await user.fill(screen.getByRole('textbox', { name }), value);
        });
      await click('Create food');
      await fill('Food name', 'Lunch bowl');
      searchFoods.mockRejectedValueOnce(new Error('Offline'));
      await click('Add ingredient');
      const message = await screen.findByText('Could not find ingredients.');
      const center = (element) => {
        const bounds = element.getBoundingClientRect();
        return bounds.top + bounds.height / 2;
      };
      const checkVisibility = (scope, text) => {
        const control = scope.getByRole('group', { name: 'Food visibility' });
        const heading = scope.getByRole('heading', { name: 'Visibility' });
        const description = scope.getByText(text);
        const bounds = description.getBoundingClientRect();
        expect(bounds.left).toBeCloseTo(heading.getBoundingClientRect().left, 0);
        expect(bounds.right).toBeLessThan(control.getBoundingClientRect().left);
        expect(description.scrollWidth).toBeLessThanOrEqual(description.clientWidth);
        const blockCenter = (heading.getBoundingClientRect().top + bounds.bottom) / 2;
        expect(Math.abs(center(control) - blockCenter)).toBeLessThan(2);
      };
      checkVisibility(screen, 'Signed-in users can find and reuse it.');
      expect(Math.abs(center(message) - center(button('Retry')))).toBeLessThan(2);
      await click('Close search');
      for (const name of ['Rice', 'Herb oil', 'Seasoning blend']) {
        await click('Add ingredient');
        await click('Create ingredient');
        await fill('Food name', name);
      }
      await fill('Calories', '8');
      const tree = screen.getByRole('navigation', { name: 'Food tree' });
      const active = within(tree).getByRole('button', { current: true });
      expect(active.textContent).toMatch(/Seasoning blend.*8 kcal/);
      expect(tree.scrollWidth).toBeLessThanOrEqual(tree.clientWidth);
      const pane = screen.getByRole('region', { name: 'Create food' }).parentElement.parentElement;
      expect(pane.scrollWidth).toBeLessThanOrEqual(pane.clientWidth);
      const rice = within(tree).getByRole('button', { name: width >= 900 ? 'Edit Rice' : /Rice/ });
      await press(rice);
      await expect.element(screen.getByLabelText('Food name')).toHaveValue('Rice');
      await fill('Servings of Herb oil', '0');
      await click('Done');
      const expectSingleLine = (text) => {
        const hint = screen.getByText(text);
        const lineHeight = parseFloat(getComputedStyle(hint).lineHeight);
        expect(hint.offsetHeight).toBeLessThanOrEqual(Math.ceil(lineHeight));
        expect(hint.scrollWidth).toBeLessThanOrEqual(hint.clientWidth);
      };
      expectSingleLine('More than 0');
      await fill('Servings of Herb oil', '1.12345');
      expectSingleLine('Max 4 decimals');
      await fill('Servings of Herb oil', '0.5');
      expect(screen.queryByText('Max 4 decimals')).not.toBeInTheDocument();
      await click('Done');
      await expect.element(screen.getByLabelText('Food name')).toHaveValue('Lunch bowl');
      await fill('Servings of Rice', '3');
      await click('Review foods');
      const review = (name) => within(screen.getByRole('group', { name: 'Review ' + name }));
      await expect.element(review('Lunch bowl').getByText('12')).toBeVisible();
      await expect.element(review('Rice').getByText('4')).toBeVisible();
      await press(review('Seasoning blend').getByRole('button', { name: 'Private' }));
      checkVisibility(review('Seasoning blend'), 'Only you can see it.');
      expect(review('Herb oil').getByRole('alert').textContent).toContain('private ingredients');
      await expect.element(button(/Publish 3/)).toBeDisabled();
      expect(createFood).not.toHaveBeenCalled();
      await press(review('Seasoning blend').getByRole('button', { name: 'Public' }));
      await expect.element(button('Publish 4 & add to meal')).toBeEnabled();
      expect(pane.scrollWidth).toBeLessThanOrEqual(pane.clientWidth);
    },
  );
});
