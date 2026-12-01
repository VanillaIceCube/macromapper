import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import { Box, ButtonBase, Collapse, Stack, Typography, useMediaQuery } from '@mui/material';
import { useId, useState } from 'react';
import { MACRO_CALORIE_FIELDS, percentageOf } from '../../domain/nutrition';
import { formatNutritionAmount, formatNutritionShare } from '../../utils/nutritionFormatting';
import MacroCalorieBar from './MacroCalorieBar';
import MacroLegend from './MacroLegend';
import NutrientFooter from './NutrientFooter';
import { foodPortionCalories } from './nutritionPresentation';
import './MealFoodRow.css';

export default function MealFoodRow({
  name,
  food,
  mealTotals,
  portion,
  renderControls,
  renderGrams,
  recipe = false,
  ingredientLink,
  children,
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
  const share = formatNutritionShare(food.percentage);
  const calories = formatNutritionAmount(foodPortionCalories(food));
  const detailsLabel = (
    <span className="meal-food-detail-action" aria-hidden="true">
      Details <ChevronRightIcon className="meal-food-chevron" />
    </span>
  );
  return (
    <>
      <div
        className={`meal-food-summary ${renderControls ? 'meal-food-editable' : 'meal-food-saved'}`}
      >
        <div className="meal-item-row">
          <div className="meal-food-heading">
            <ButtonBase
              className="meal-item-name"
              aria-label={`${open ? 'Hide' : 'Show'} ${recipe ? 'details' : 'macro breakdown'} for ${name}`}
              aria-controls={id}
              aria-expanded={open}
              aria-description={renderControls ? `${calories} kcal` : undefined}
              aria-describedby={renderControls ? undefined : `${id}-serving ${id}-calories`}
              onClick={() => setOpen((wasOpen) => !wasOpen)}
            >
              <Typography
                component="span"
                variant="body2"
                sx={{ fontWeight: 750, lineHeight: 1.35, overflowWrap: 'anywhere' }}
              >
                {name}
              </Typography>
            </ButtonBase>
            {renderControls && ingredientLink}
          </div>
          {renderControls ? (
            <>
              <ButtonBase
                className="meal-edit-details"
                aria-label={`Details for ${name}`}
                aria-expanded={open}
                aria-controls={id}
                onClick={() => setOpen(!open)}
              >
                <ChevronRightIcon className="meal-food-chevron" />
              </ButtonBase>
              {renderControls(open)}
            </>
          ) : (
            <>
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
                {ingredientLink}
                {!recipe && food.percentage != null && (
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
              <span className="meal-item-readout" aria-label={`${name} calories`}>
                <Typography
                  id={`${id}-calories`}
                  component="span"
                  variant="body2"
                  className="numeric-data"
                  sx={{ fontWeight: 700 }}
                >
                  <span>{calories}</span> kcal
                </Typography>
                {detailsLabel}
              </span>
            </>
          )}
        </div>
        <MacroCalorieBar
          name={name}
          values={food}
          widthPercentage={food.relativeBarWidth}
          height={5}
        />
      </div>
      <div id={id} inert={!open} aria-hidden={!open || undefined}>
        <Collapse in={open} timeout={reduceMotion ? 0 : 'auto'} unmountOnExit>
          <div className={recipe ? 'meal-item-macros meal-recipe-facts' : 'meal-item-macros'}>
            <div
              role="group"
              aria-label={recipe ? `${name} macro quantities` : `${name} share of meal macros`}
            >
              <MacroLegend
                values={food}
                percentages={
                  recipe
                    ? undefined
                    : Object.fromEntries(
                        MACRO_CALORIE_FIELDS.map(({ key }) => [
                          key,
                          percentageOf(food[key], mealTotals[key]),
                        ]),
                      )
                }
                showBars={!recipe}
                renderGrams={renderGrams}
              />
            </div>
            <NutrientFooter
              variant={recipe || renderControls ? 'recipe' : 'food'}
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
