import CalendarMonthOutlinedIcon from '@mui/icons-material/CalendarMonthOutlined';
import { Button } from '@mui/material';
import { usePickerContext } from '@mui/x-date-pickers/hooks';
import AppDatePicker from '../app-core/AppDatePicker';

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
        minWidth: { xs: 126, sm: 142 },
        minHeight: 40,
        px: 1.25,
        color: 'var(--surface-text)',
        fontWeight: 800,
      }}
    >
      {caption}
    </Button>
  );
}

export default function DiaryDatePicker({ controlRef, date, label, onSelect }) {
  return (
    <AppDatePicker
      label="Choose diary date"
      value={date}
      onChange={onSelect}
      required
      field={DiaryDateButton}
      fieldProps={{ date, caption: label }}
      anchorEl={() => controlRef.current}
    />
  );
}
