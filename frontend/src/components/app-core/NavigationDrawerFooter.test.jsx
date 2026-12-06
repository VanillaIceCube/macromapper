import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import NavigationDrawerFooter from './NavigationDrawerFooter';

vi.mock('../../services/feedback/feedbackClient', async (original) => ({
  ...(await original()),
  loadFeedbackRepository: vi.fn().mockResolvedValue('VanillaIceCube/macromapper'),
}));

test('places Send Feedback before Settings and opens Settings from the keyboard', async () => {
  const user = userEvent.setup();
  const onOpenSettings = vi.fn();
  renderWithProviders(<NavigationDrawerFooter onOpenSettings={onOpenSettings} />);

  const feedback = await screen.findByRole('button', { name: 'Send feedback' });
  const settings = screen.getByRole('button', { name: 'Settings' });
  await user.tab();
  expect(feedback).toHaveFocus();
  await user.tab();
  expect(settings).toHaveFocus();
  expect(onOpenSettings).not.toHaveBeenCalled();
  await user.keyboard('{Enter}');
  expect(onOpenSettings).toHaveBeenCalledTimes(1);
});
