import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import { Box, ButtonBase, Collapse, Stack, Typography, useMediaQuery } from '@mui/material';
import { useId, useState } from 'react';
import { MACRO_CALORIE_FIELDS, percentageOf } from '../../domain/nutrition';
import { formatNutritionAmount, formatNutritionShare } from '../../utils/nutritionFormatting';
import MacroCalorieBar from './MacroCalorieBar';
import MacroLegend from './MacroLegend';
import NutrientFooter from './NutrientFooter';
import styles from './MealFoodRow.module.css';

export default function MealFoodRow({
  food,
  mealTotals,
  portion,
  controls,
  renderGrams,
  recipe = false,
  ingredientLink,
  expanded,
  onToggle,
  children,
}) {
  const { name } = food.item;
  const id = useId();
  const [locallyOpen, setLocallyOpen] = useState(false);
  const open = expanded ?? locallyOpen;
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
  const share = formatNutritionShare(food.percentage);
  const calories = formatNutritionAmount(food.portionCalories);
  const toggleDetails = onToggle ?? (() => setLocallyOpen((wasOpen) => !wasOpen));
  const nameButton = (
    <ButtonBase
      className={styles.mealItemName}
      aria-label={`${open ? 'Hide' : 'Show'} ${recipe ? 'details' : 'macro breakdown'} for ${name}`}
      aria-controls={id}
      aria-expanded={open}
      aria-description={controls ? `${calories} kcal` : undefined}
      aria-describedby={controls ? undefined : `${id}-serving ${id}-calories`}
      onClick={toggleDetails}
    >
      <Typography
        component="span"
        variant="body2"
        sx={{ fontWeight: 750, lineHeight: 1.35, overflowWrap: 'anywhere' }}
      >
        {name}
      </Typography>
    </ButtonBase>
  );
  return (
    <>
      <div
        className={`${styles.mealFoodSummary} ${controls ? styles.mealFoodEditable : styles.mealFoodSaved}`}
      >
        <div className={styles.mealItemRow}>
          {controls ? (
            <>
              <div className={styles.mealFoodHeading} data-meal-food-heading>
                {nameButton}
                {ingredientLink}
                <ButtonBase
                  className={styles.mealEditDetails}
                  data-meal-edit-details
                  aria-label={`Details for ${name}`}
                  aria-expanded={open}
                  aria-controls={id}
                  onClick={toggleDetails}
                >
                  <ChevronRightIcon className={styles.mealFoodChevron} />
                </ButtonBase>
              </div>
              {controls}
            </>
          ) : (
            <>
              {nameButton}
              <Stack
                id={`${id}-serving`}
                direction="row"
                spacing={0.6}
                useFlexGap
                className={styles.mealItemServing}
              >
                <Box sx={{ typography: 'caption', minWidth: 0, overflowWrap: 'anywhere' }}>
                  {portion}
                </Box>
                {ingredientLink}
                {!recipe && food.percentage != null && (
                  <Typography
                    component="span"
                    variant="caption"
                    className={`numeric-data ${styles.mealItemShare}`}
                    aria-label={`${share} of meal calories`}
                  >
                    {share}
                  </Typography>
                )}
              </Stack>
              <Typography
                component="span"
                variant="body2"
                className={`${styles.mealItemCalories} numeric-data`}
                aria-label={`${name} calories`}
                sx={{ fontWeight: 700 }}
              >
                <span id={`${id}-calories`}>{calories} kcal</span>
              </Typography>
              <span className={styles.mealFoodDetailAction} aria-hidden="true">
                Details <ChevronRightIcon className={styles.mealFoodChevron} />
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
          <div
            className={
              recipe ? `${styles.mealItemMacros} ${styles.mealRecipeFacts}` : styles.mealItemMacros
            }
            data-meal-item-macros
          >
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
              variant={recipe || controls ? 'recipe' : 'food'}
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
