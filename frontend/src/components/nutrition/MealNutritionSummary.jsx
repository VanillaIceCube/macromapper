import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { Box, Button, Collapse, Paper, Typography } from '@mui/material';
import { useId, useState } from 'react';
import { itemCalorieContributions } from '../../domain/nutrition';
import CalorieContributionChart from './CalorieContributionChart';
import MacroCalorieSplit from './MacroCalorieSplit';
import NutrientFooter from './NutrientFooter';

export default function MealNutritionSummary({ items, values }) {
  const [showItems, setShowItems] = useState(false);
  const chartId = useId();
  const contributions = itemCalorieContributions(items);

  return (
    <Paper
      component="section"
      aria-label="Meal macro breakdown"
      elevation={0}
      sx={{
        p: 1.5,
        border: '1px solid var(--atlas-border)',
        containerType: 'inline-size',
        '& > dl': { mt: 1, pt: 1 },
      }}
    >
      <Typography component="h4" variant="subtitle2" sx={{ fontWeight: 750, mb: 1 }}>
        Macro Balance
      </Typography>
      <MacroCalorieSplit values={values} variant="mini" />
      <NutrientFooter values={values} label="Additional meal nutrients" />
      {contributions.length > 0 && (
        <>
          <Button
            size="small"
            aria-controls={chartId}
            aria-expanded={showItems}
            endIcon={
              <ExpandMoreIcon sx={{ transform: showItems ? 'rotate(180deg)' : undefined }} />
            }
            onClick={() => setShowItems((value) => !value)}
            sx={{ px: 0.5, mt: 0.5, color: 'text.secondary' }}
          >
            Calories by meal item
          </Button>
          <Box id={chartId}>
            <Collapse in={showItems} unmountOnExit>
              <CalorieContributionChart
                contributions={contributions}
                title="Calories by Meal Item"
                chartAriaLabel="Meal item calorie chart"
                otherKey="other-components"
              />
            </Collapse>
          </Box>
        </>
      )}
    </Paper>
  );
}
