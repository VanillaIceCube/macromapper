import { Divider, Paper, Typography } from '@mui/material';

export default function MealItemsSection({ children, label = 'Meal Items' }) {
  return (
    <Paper
      component="section"
      variant="outlined"
      aria-label={label}
      className="meal-items-section"
      sx={{ minWidth: 0, p: 1 }}
    >
      <Typography component="h4" variant="subtitle2" sx={{ fontWeight: 800 }}>
        Meal items
      </Typography>
      <Divider
        aria-hidden="true"
        sx={{ mt: 0.75, mb: 0.5, borderColor: 'var(--atlas-border-strong)' }}
      />
      {children}
    </Paper>
  );
}
