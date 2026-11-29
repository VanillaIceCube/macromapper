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
              p: 1,
              '& .rdp-root': {
                '--rdp-accent-color': 'var(--atlas-mineral-dark)',
                '--rdp-day-width': { xs: 'min(34px, calc((100vw - 48px) / 7))', sm: '38px' },
                '--rdp-day_button-width': 'var(--rdp-day-width)',
              },
            },
          },
        }}
      >
        <DayPicker
          mode="single"
          required
          autoFocus
          fixedWeeks
          captionLayout="dropdown"
          navLayout="after"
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
