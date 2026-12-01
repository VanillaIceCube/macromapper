import { createRef } from 'react';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import DiaryDatePicker from './DiaryDatePicker';

test('the diary date button opens on the displayed day and reports the selected local date', async () => {
  const user = userEvent.setup();
  const onSelect = vi.fn();
  const controlRef = createRef();
  renderWithProviders(
    <div ref={controlRef}>
      <DiaryDatePicker
        controlRef={controlRef}
        date="2028-02-29"
        label="Feb 29"
        onSelect={onSelect}
      />
    </div>,
  );
  const button = screen.getByRole('button', { name: 'choose diary date, current date 2028-02-29' });
  expect(button).toHaveTextContent('Feb 29');
  await user.click(button);
  expect(button).toHaveAttribute('aria-expanded', 'true');
  expect(
    screen.getByRole('gridcell', { name: 'Tuesday, February 29, 2028', selected: true }),
  ).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Clear date' })).not.toBeInTheDocument();
  await user.click(screen.getByRole('gridcell', { name: 'Monday, February 28, 2028' }));
  expect(onSelect).toHaveBeenCalledExactlyOnceWith('2028-02-28');
  expect(button).toHaveAttribute('aria-expanded', 'false');
});
