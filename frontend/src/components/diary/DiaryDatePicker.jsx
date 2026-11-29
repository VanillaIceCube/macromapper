import { DayPicker } from '@daypicker/react';
import '@daypicker/react/style.css';
import CalendarMonthOutlinedIcon from '@mui/icons-material/CalendarMonthOutlined';
import { Button, Popover } from '@mui/material';
import { useState } from 'react';

export default function DiaryDatePicker({ controlRef, date, label, onSelect }) {
  const [visibleMonth, setVisibleMonth] = useState(null);
  const open = visibleMonth !== null;
  const selected = new Date(`${date}T12:00:00`);

  return (
    <>
      <Button
        aria-label={`choose diary date, current date ${date}`}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? 'diary-calendar' : undefined}
        startIcon={<CalendarMonthOutlinedIcon />}
        onClick={() => setVisibleMonth(selected)}
        sx={{
          minWidth: { xs: 126, sm: 142 },
          minHeight: 40,
          px: 1.25,
          color: 'var(--surface-text)',
          fontWeight: 800,
        }}
      >
        {label}
      </Button>
      <Popover
        open={open}
        elevation={3}
        transitionDuration={0}
        anchorEl={() => controlRef.current}
        onClose={() => setVisibleMonth(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'right' }}
        slotProps={{
          paper: {
            id: 'diary-calendar',
            role: 'dialog',
            'aria-label': 'Choose diary date',
            'aria-modal': true,
            sx: {
              p: 1.5,
              pt: 0.25,
              border: '1px solid var(--atlas-border)',
              borderRadius: 'var(--atlas-radius-surface)',
              '& .rdp-root': {
                '--rdp-accent-color': 'var(--atlas-mineral-dark)',
                '--rdp-dropdown-gap': '1.5rem',
                '--rdp-day-width': 'min(38px, calc((100vw - 58px) / 7))',
                '--rdp-day-height': 'var(--rdp-day-width)',
                '--rdp-day_button-width': 'var(--rdp-day-width)',
                '--rdp-day_button-height': 'var(--rdp-day-height)',
                fontVariantNumeric: 'tabular-nums',
              },
              '& .rdp-day': { p: 0 },
              '& .rdp-month_caption': { fontSize: '1rem', alignItems: 'center' },
              '& .rdp-month_grid': { borderTop: '1px solid var(--atlas-border)' },
              '& .rdp-selected .rdp-day_button': {
                bgcolor: 'var(--atlas-mineral-dark)',
                color: 'white',
                fontSize: '1rem',
              },
              '& .rdp-day_button:focus-visible': {
                outline: '2px solid var(--surface-text)',
                outlineOffset: -3,
              },
            },
          },
        }}
      >
        <DayPicker
          mode="single"
          required
          autoFocus
          captionLayout="dropdown"
          navLayout="around"
          startMonth={new Date(selected.getFullYear() - 100, 0)}
          endMonth={new Date(selected.getFullYear() + 100, 11)}
          month={visibleMonth ?? selected}
          onMonthChange={setVisibleMonth}
          selected={selected}
          onSelect={(day) => {
            onSelect(day);
            setVisibleMonth(null);
          }}
        />
      </Popover>
    </>
  );
}
