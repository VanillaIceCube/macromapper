import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import { Box, ButtonBase, Collapse, Stack, Typography, useMediaQuery } from '@mui/material';
import { useId, useState } from 'react';
import { MACRO_CALORIE_FIELDS, percentageOf } from '../../domain/nutrition';
import { formatNutritionAmount, formatNutritionShare } from '../../utils/nutritionFormatting';
import MacroCalorieBar from './MacroCalorieBar';
import MacroLegend from './MacroLegend';
import NutrientFooter from './NutrientFooter';
import './MealFoodRow.css';

export default function MealFoodRow({
  name,
  food,
  mealTotals,
  portion,
  calories = food.calories,
  controls,
  children,
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const desktop = useMediaQuery((theme) => theme.breakpoints.up('md'));
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
  const showDetails = desktop || open;
  const share = formatNutritionShare(food.percentage);
  const title = (
    <Typography
      component="span"
      variant="body2"
      sx={{ display: 'block', fontWeight: 750, lineHeight: 1.35, overflowWrap: 'anywhere' }}
    >
      {name}
    </Typography>
  );
  return (
    <>
      <div className={`meal-food-summary ${controls ? 'meal-food-editable' : 'meal-food-saved'}`}>
        <div className="meal-item-row">
          <div className="meal-item-description">
            {desktop ? (
              title
            ) : (
              <ButtonBase
                className="meal-item-name"
                aria-label={`${open ? 'Hide' : 'Show'} macro breakdown for ${name}`}
                aria-controls={id}
                aria-expanded={open}
                aria-describedby={controls ? undefined : `${id}-serving`}
                onClick={() => setOpen((current) => !current)}
              >
                <ChevronRightIcon fontSize="inherit" />
                {title}
              </ButtonBase>
            )}
            <Stack
              id={`${id}-serving`}
              direction="row"
              spacing={0.6}
              useFlexGap
              className="meal-item-serving"
            >
              <Box sx={{ typography: 'caption', minWidth: 0, overflowWrap: 'anywhere' }}>
                {portion}
              </Box>
              <Typography variant="caption" aria-hidden>
                ·
              </Typography>
              <Typography
                component="span"
                variant="caption"
                className="numeric-data"
                aria-label={`${name} calories`}
              >
                <span>{formatNutritionAmount(calories)}</span> kcal
              </Typography>
              {!controls && food.percentage != null && (
                <Typography
                  component="span"
                  variant="caption"
                  className="numeric-data meal-item-share"
                  aria-label={`${share} of meal calories`}
                >
                  {share}
                </Typography>
              )}
            </Stack>
          </div>
          {controls}
        </div>
        <MacroCalorieBar
          name={name}
          values={food}
          widthPercentage={food.relativeBarWidth}
          height={5}
        />
      </div>
      <div id={id} inert={!showDetails} aria-hidden={!showDetails || undefined}>
        <Collapse in={showDetails} timeout={desktop || reduceMotion ? 0 : 'auto'} unmountOnExit>
          <div className="meal-item-macros">
            <div role="group" aria-label={`${name} share of meal macros`}>
              <MacroLegend
                values={food}
                percentages={Object.fromEntries(
                  MACRO_CALORIE_FIELDS.map(({ key }) => [
                    key,
                    percentageOf(food[key], mealTotals[key]),
                  ]),
                )}
                showBars
              />
            </div>
            <NutrientFooter
              variant="food"
              values={food}
              label={`Additional food nutrients for ${name}`}
            />
            {children}
          </div>
        </Collapse>
      </div>
    </>
  );
}
