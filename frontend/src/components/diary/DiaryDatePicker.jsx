import CalendarMonthOutlinedIcon from '@mui/icons-material/CalendarMonthOutlined';
import { Box, Button } from '@mui/material';
import { usePickerContext } from '@mui/x-date-pickers/hooks';
import Calendar from '../app-core/Calendar';

function DiaryDateButton({ date, caption }) {
  const { open, setOpen, triggerRef } = usePickerContext();

  return (
    <Button
      ref={triggerRef}
      aria-label={`choose diary date, current date ${date}`}
      aria-haspopup="dialog"
      aria-expanded={open}
      startIcon={<CalendarMonthOutlinedIcon />}
      onClick={() => setOpen(!open)}
      sx={{
        minWidth: { xs: 44, sm: 142 },
        minHeight: { xs: 44, sm: 40 },
        '& .MuiButton-startIcon': { ml: { xs: 0, sm: -0.5 }, mr: { xs: 0, sm: 1 } },
        px: 1.25,
        color: 'var(--surface-text)',
        fontWeight: 800,
      }}
    >
      <Box component="span" sx={{ display: { xs: 'none', sm: 'inline' } }}>
        {caption}
      </Box>
    </Button>
  );
}

export default function DiaryDatePicker({ controlRef, date, label, onSelect, showTodayShortcut }) {
  return (
    <Calendar
      label="Choose diary date"
      value={date}
      onChange={onSelect}
      required
      actions={showTodayShortcut ? ['today'] : []}
      field={DiaryDateButton}
      fieldProps={{ date, caption: label }}
      anchorEl={() => controlRef.current}
    />
  );
}
