import { useId, useRef, useState } from 'react';
import { Backdrop, ClickAwayListener, IconButton } from '@mui/material';
import CalendarTodayOutlined from '@mui/icons-material/CalendarTodayOutlined';
import ChevronLeftRounded from '@mui/icons-material/ChevronLeftRounded';
import ChevronRightRounded from '@mui/icons-material/ChevronRightRounded';
import ExpandMoreRounded from '@mui/icons-material/ExpandMoreRounded';
import { AdapterDateFns } from '@mui/x-date-pickers/AdapterDateFns';
import { DatePicker } from '@mui/x-date-pickers/DatePicker';
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider';
import { MonthCalendar } from '@mui/x-date-pickers/MonthCalendar';
import { YearCalendar } from '@mui/x-date-pickers/YearCalendar';
import { addMonths, format, isSameMonth, parseISO, setYear } from 'date-fns';
import styles from './Calendar.module.css';

const firstDate = parseISO('0001-01-01');
const lastDate = parseISO('9999-12-31');
const yearsPerPage = 12;
const lastYearPage = Math.floor((lastDate.getFullYear() - 1) / yearsPerPage);

function CalendarPopperRoot({ ownerState, ...props }) {
  return (
    <>
      {ownerState.open && (
        <Backdrop open invisible data-testid="calendar-backdrop" sx={{ zIndex: 'modal' }} />
      )}
      <div {...props} />
    </>
  );
}

function YearMenu({ currentMonth, onChange }) {
  const [page, setPage] = useState(() =>
    Math.floor((currentMonth.getFullYear() - 1) / yearsPerPage),
  );
  const firstYear = Math.min(page * yearsPerPage + 1, lastDate.getFullYear() - yearsPerPage + 1);
  const lastYear = firstYear + yearsPerPage - 1;

  return (
    <>
      <div className={styles.yearRange}>
        <IconButton
          aria-label="Previous 12 years"
          disabled={page === 0}
          onClick={() => setPage(page - 1)}
        >
          <ChevronLeftRounded />
        </IconButton>
        <span aria-live="polite">
          {firstYear}–{lastYear}
        </span>
        <IconButton
          aria-label="Next 12 years"
          disabled={page === lastYearPage}
          onClick={() => setPage(page + 1)}
        >
          <ChevronRightRounded />
        </IconButton>
      </div>
      <YearCalendar
        aria-label="Calendar year"
        value={currentMonth}
        minDate={setYear(firstDate, firstYear)}
        maxDate={setYear(lastDate, lastYear)}
        yearsPerRow={4}
        autoFocus
        onChange={onChange}
      />
    </>
  );
}

function CalendarHeader({ currentMonth, onMonthChange, labelId }) {
  const [menu, setMenu] = useState(null);
  const menuId = useId();
  const triggerRef = useRef(null);

  function toggleMenu(event, next) {
    triggerRef.current = event.currentTarget;
    setMenu(menu === next ? null : next);
  }

  function closeMenu() {
    setMenu(null);
    triggerRef.current?.focus({ preventScroll: true });
  }

  function choose(date) {
    onMonthChange(date);
    closeMenu();
  }

  function stepMonth(amount) {
    setMenu(null);
    onMonthChange(addMonths(currentMonth, amount));
  }

  return (
    <ClickAwayListener onClickAway={() => setMenu(null)}>
      <div
        className={styles.header}
        onBlur={(event) => {
          if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget))
            setMenu(null);
        }}
        onKeyDownCapture={(event) => {
          if (menu && event.key === 'Escape') {
            event.preventDefault();
            event.stopPropagation();
            closeMenu();
          }
        }}
      >
        <span id={labelId} className={styles.visuallyHidden} aria-live="polite">
          {format(currentMonth, 'MMMM yyyy')}
        </span>
        {['month', 'year'].map((kind) => {
          const value = format(currentMonth, kind === 'month' ? 'MMMM' : 'yyyy');
          return (
            <button
              key={kind}
              className={styles.choiceButton}
              type="button"
              aria-label={`Choose ${kind}, ${value}`}
              aria-expanded={menu === kind}
              aria-controls={menu === kind ? menuId : undefined}
              onClick={(event) => toggleMenu(event, kind)}
            >
              {value}
              <ExpandMoreRounded aria-hidden="true" />
            </button>
          );
        })}
        <div className={styles.navigation}>
          <IconButton
            aria-label="Previous month"
            disabled={isSameMonth(currentMonth, firstDate)}
            onClick={() => stepMonth(-1)}
          >
            <ChevronLeftRounded />
          </IconButton>
          <IconButton
            aria-label="Next month"
            disabled={isSameMonth(currentMonth, lastDate)}
            onClick={() => stepMonth(1)}
          >
            <ChevronRightRounded />
          </IconButton>
        </div>
        {menu && (
          <div id={menuId} className={styles.choicePanel}>
            {menu === 'month' ? (
              <MonthCalendar
                aria-label="Calendar month"
                value={currentMonth}
                minDate={firstDate}
                maxDate={lastDate}
                monthsPerRow={3}
                autoFocus
                onChange={choose}
              />
            ) : (
              <YearMenu currentMonth={currentMonth} onChange={choose} />
            )}
          </div>
        )}
      </div>
    </ClickAwayListener>
  );
}

export default function Calendar({
  label = 'Date',
  value,
  onChange,
  onInvalidDate,
  disabled,
  required = false,
  actions = required ? ['today'] : ['today', 'clear'],
  field,
  fieldProps,
  textFieldProps,
  anchorEl,
}) {
  const [invalidInput, setInvalidInput] = useState(null);

  return (
    <LocalizationProvider dateAdapter={AdapterDateFns}>
      <DatePicker
        label={label}
        format="P"
        value={value ? parseISO(value) : invalidInput}
        onChange={(date, { validationError }) => {
          if (!validationError) {
            setInvalidInput(null);
            onChange(date ? format(date, 'yyyy-MM-dd') : null);
          } else if (onInvalidDate) {
            // Keep the typed sections editable while the form clears its last valid date.
            setInvalidInput(date);
            onInvalidDate();
          }
        }}
        disabled={disabled}
        minDate={firstDate}
        maxDate={lastDate}
        views={['day']}
        closeOnSelect
        showDaysOutsideCurrentMonth
        fixedWeekNumber={6}
        desktopModeMediaQuery="(min-width: 600px) and (pointer: fine)"
        dayOfWeekFormatter={(day) => format(day, 'EEEEEE')}
        localeText={{ clearButtonLabel: 'Clear date' }}
        slots={{
          calendarHeader: CalendarHeader,
          openPickerIcon: CalendarTodayOutlined,
          ...(field && { field }),
        }}
        slotProps={{
          field: fieldProps,
          textField: {
            size: 'small',
            fullWidth: true,
            required,
            ...textFieldProps,
            className: [styles.field, textFieldProps?.className].filter(Boolean).join(' '),
          },
          openPickerButton: { 'aria-label': `Open ${label.toLowerCase()} calendar`, size: 'small' },
          toolbar: { hidden: true },
          day: ({ day }) => ({ 'aria-label': format(day, 'EEEE, MMMM d, yyyy') }),
          desktopPaper: { className: styles.calendar },
          mobilePaper: { className: styles.calendar, 'aria-label': label },
          dialog: { className: styles.mobileDialog },
          popper: {
            slots: { root: CalendarPopperRoot },
            placement: 'bottom-end',
            'aria-label': label,
            ...(anchorEl && { anchorEl }),
          },
          actionBar: {
            className: styles.actions,
            actions,
          },
        }}
      />
    </LocalizationProvider>
  );
}
