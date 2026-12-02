import { DayPicker } from '@daypicker/react';
import '@daypicker/react/style.css';
import CalendarMonthOutlinedIcon from '@mui/icons-material/CalendarMonthOutlined';
import { Box, Button, Popover } from '@mui/material';
import { useState } from 'react';

export default function DiaryDatePicker({ controlRef, date, label, onSelect, showTodayShortcut }) {
  const [visibleMonth, setVisibleMonth] = useState(null);
  const open = visibleMonth !== null;
  const selected = new Date(`${date}T12:00:00`);

  const selectDay = (day) => {
    onSelect(day);
    setVisibleMonth(null);
  };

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
          minWidth: { xs: 44, sm: 142 },
          minHeight: { xs: 44, sm: 40 },
          px: 1.25,
          '& .MuiButton-startIcon': { ml: { xs: 0, sm: -0.5 }, mr: { xs: 0, sm: 1 } },
          color: 'var(--surface-text)',
          fontWeight: 800,
        }}
      >
        <Box component="span" sx={{ display: { xs: 'none', sm: 'inline' } }}>
          {label}
        </Box>
      </Button>
      <Popover
        open={open}
        elevation={2}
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
                '--rdp-outside-opacity': 1,
                '--rdp-dropdown-gap': '1.5rem',
                '--rdp-nav_button-width': '1.875rem',
                '--rdp-day-width': 'min(38px, calc((100vw - 4.75rem) / 7))',
                '--rdp-day-height': 'var(--rdp-day-width)',
                '--rdp-day_button-width': 'var(--rdp-day-width)',
                '--rdp-day_button-height': 'var(--rdp-day-height)',
                '--rdp-weekday-padding': '0.25rem 0',
                '--rdp-selected-border': '3px solid transparent',
                fontVariantNumeric: 'tabular-nums',
                fontSize: '0.9375rem',
              },
              '& .rdp-day': { p: 0 },
              '& .rdp-month_caption': { fontSize: '1rem', alignItems: 'center' },
              '& .rdp-caption_label .rdp-chevron': { width: 12, height: 12, ml: 0.25 },
              '& .rdp-weekday': { color: 'var(--muted-text)', opacity: 1, fontWeight: 600 },
              '& .rdp-outside': { color: 'var(--muted-text)' },
              '& .rdp-today:not(.rdp-selected) .rdp-day_button': {
                fontWeight: 700,
                textDecoration: 'underline',
                textUnderlineOffset: '0.2em',
              },
              '@media (hover: hover)': {
                '& .rdp-day:not(.rdp-selected) .rdp-day_button:hover': {
                  bgcolor: 'var(--atlas-mineral-soft)',
                },
                '& .rdp-dropdown_root:hover .rdp-caption_label': {
                  color: 'var(--atlas-mineral-dark)',
                },
              },
              '& .rdp-selected .rdp-day_button': {
                bgcolor: 'var(--atlas-mineral-dark)',
                backgroundClip: 'padding-box',
                color: 'white',
                fontSize: '0.9375rem',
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
          showOutsideDays
          captionLayout="dropdown"
          navLayout="around"
          startMonth={new Date(selected.getFullYear() - 100, 0)}
          endMonth={new Date(selected.getFullYear() + 100, 11)}
          month={visibleMonth ?? selected}
          onMonthChange={setVisibleMonth}
          selected={selected}
          onSelect={selectDay}
        />
        {showTodayShortcut && (
          <Box sx={{ mt: 0.75, pt: 0.5, borderTop: '1px solid var(--atlas-border)' }}>
            <Button
              fullWidth
              onClick={() => selectDay(new Date())}
              sx={{ minHeight: 44, color: 'var(--atlas-mineral-dark)' }}
            >
              Go to today
            </Button>
          </Box>
        )}
      </Popover>
    </>
  );
}
