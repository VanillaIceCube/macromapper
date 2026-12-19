import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined';
import { IconButton, InputBase, MenuItem, Select, Stack, Typography } from '@mui/material';
import { useRef, useState } from 'react';
import {
  displayedPortionOptions,
  editingUnitLabel,
  portionOptionLabel,
  roundedNumberString,
  selectedPortion,
  servingAmountValue,
} from '../../domain/meal-item';
import { mealNutrientTotal, servingsValue } from '../../domain/nutrition';
import { formatConfidenceScore } from '../../utils/nutritionFormatting';
import MealFoodRow from '../nutrition/MealFoodRow';
import MealItemsSection from '../nutrition/MealItemsSection';
import NutritionSourceDetails from '../nutrition/NutritionSourceDetails';
import { draftFoodSourceLabel } from '../nutrition/nutritionPresentation';
import editorStyles from './MealEditorDialog.module.css';

const researchLabels = {
  no_source_found: 'No matching nutrition source found',
  failed: 'Nutrition source retrieval failed',
  not_attempted: 'Nutrition research was not completed',
  not_recorded: 'Legacy evidence coverage was not recorded',
};

const nutrientSourceLabels = {
  official_verified: 'Official source verified',
  internal_ai_estimate: 'Internal AI estimate',
  external_ai_estimate: 'External AI estimate',
  user_entered: 'User entered',
};

export default function MealItemEditorList({ items, mealTotals, ...actions }) {
  return (
    <MealItemsSection
      items={items}
      mealCalories={mealTotals.calories}
      ingredientShortcut
      renderFood={(food, view) => (
        <MealItemEditorRow food={food} mealTotals={mealTotals} {...view} {...actions} />
      )}
    >
      <Typography variant="body2" color="text.secondary" sx={{ py: 1 }}>
        No meal items yet
      </Typography>
    </MealItemsSection>
  );
}

function PortionNumber({
  item,
  field,
  className,
  label,
  unit,
  value,
  readOnly,
  parentServings = 1,
  onEditPortion,
}) {
  const isQuantity = field === 'servings';
  const [text, setText] = useState(null);
  const originalRef = useRef('');
  const cancelledRef = useRef(false);
  const locked = text === null && readOnly;
  function readEdit(input) {
    const raw = input.value;
    if (input.validity.badInput || raw === originalRef.current) return null;
    if (raw === '') {
      return isQuantity || item.ingredients?.length ? null : { item, field, value: '' };
    }
    const amount = input.valueAsNumber;
    if (
      !Number.isFinite(amount) ||
      amount < 0 ||
      (isQuantity && amount === 0) ||
      (originalRef.current !== '' && amount === Number(originalRef.current))
    ) {
      return null;
    }
    // Ingredient grams describe the amount eaten. The draft stores a full recipe.
    return { item, field, value: parentServings === 1 ? raw : amount / parentServings };
  }
  return (
    <InputBase
      className={className}
      type="number"
      value={text ?? value}
      placeholder="-"
      readOnly={locked}
      title={locked ? 'Enter calories for an ingredient first.' : undefined}
      endAdornment={
        unit && (
          <Typography component="span" variant="caption">
            {unit}
          </Typography>
        )
      }
      onFocus={(event) => {
        if (locked) return;
        originalRef.current = event.target.value;
        cancelledRef.current = false;
        setText(event.target.value);
        if (event.target.matches(':focus')) event.target.select();
      }}
      onChange={(event) => {
        setText(event.target.value);
        onEditPortion(readEdit(event.target));
      }}
      onBlur={(event) => {
        if (text !== null)
          onEditPortion(cancelledRef.current ? null : readEdit(event.target), true);
        setText(null);
      }}
      slotProps={{
        input: {
          min: 0,
          step: 'any',
          inputMode: 'decimal',
          style:
            unit === 'g'
              ? { width: Math.max(1.5, String(text ?? value).length) + 'ch' }
              : undefined,
          'aria-label': label + ' for ' + item.name,
          onKeyDown: (event) => {
            if (event.key !== 'Enter' && event.key !== 'Escape') return;
            event.preventDefault();
            event.stopPropagation();
            cancelledRef.current = event.key === 'Escape';
            event.currentTarget.blur();
          },
        },
      }}
    />
  );
}

function MealPortionFields({ food, onEditPortion, onPortionChange, onRemove }) {
  const { item, portionCalories } = food;
  const amount = servingAmountValue(item);
  const options = displayedPortionOptions(item);
  const activePortion = selectedPortion(item);
  const cannotScale =
    Boolean(item.ingredients?.length) && !(mealNutrientTotal(item.ingredients, 'calories') > 0);
  return (
    <div
      className={editorStyles.mealPortionLine}
      role="group"
      aria-label={'Portion of ' + item.name}
    >
      <PortionNumber
        item={item}
        field="servings"
        className={editorStyles.mealPortionCount}
        label="Quantity"
        value={amount}
        onEditPortion={onEditPortion}
      />
      <Select
        className={editorStyles.mealPortionUnit}
        variant="standard"
        disableUnderline
        value={activePortion.key || 'base'}
        inputProps={{ 'aria-label': 'Serving unit for ' + item.name }}
        onChange={(event) => onPortionChange(item.key, event.target.value)}
        renderValue={() => <span>{editingUnitLabel(activePortion, amount)}</span>}
        MenuProps={{
          slotProps: {
            list: { 'aria-label': 'Serving units for ' + item.name, sx: { p: 0.5 } },
            paper: {
              sx: {
                border: '1px solid var(--atlas-border)',
                borderRadius: 'var(--atlas-radius-surface)',
                maxWidth: 'calc(100vw - 32px)',
              },
            },
          },
        }}
      >
        {options.map((option) => (
          <MenuItem
            key={option.key || 'base'}
            value={option.key || 'base'}
            sx={{
              minHeight: 44,
              typography: 'body2',
              whiteSpace: 'normal',
              overflowWrap: 'anywhere',
              borderRadius: 'var(--atlas-radius-compact)',
              '&.Mui-selected, &:hover, &.Mui-focusVisible': {
                bgcolor: 'var(--atlas-forest-soft)',
                color: 'var(--atlas-forest-dark)',
              },
            }}
          >
            {portionOptionLabel(option)}
          </MenuItem>
        ))}
      </Select>
      <PortionNumber
        item={item}
        field="calories"
        className={editorStyles.mealPortionCalories}
        label="Calories"
        unit="kcal"
        value={portionCalories == null ? '' : roundedNumberString(portionCalories, 2)}
        readOnly={cannotScale}
        onEditPortion={onEditPortion}
      />
      <IconButton
        className={editorStyles.mealPortionRemove}
        size="small"
        aria-label={'Remove ' + item.name}
        title={'Remove ' + item.name}
        onClick={() => onRemove(item)}
      >
        <DeleteOutlineIcon fontSize="small" />
      </IconButton>
    </div>
  );
}

function MealItemEditorRow({
  food,
  mealTotals,
  recipe,
  ingredientLink,
  parentServings,
  ...actions
}) {
  const { item } = food;
  const editableGrams = !item.ingredients?.length && parentServings > 0 && servingsValue(item) > 0;
  const evidence = item.nutrient_provenance;
  const combinedConfidence = formatConfidenceScore(evidence?.confidence?.combined);
  return (
    <MealFoodRow
      food={food}
      mealTotals={mealTotals}
      recipe={recipe}
      ingredientLink={ingredientLink}
      controls={<MealPortionFields food={food} {...actions} />}
      renderGrams={
        editableGrams
          ? (key, label) => (
              <PortionNumber
                item={item}
                field={key}
                className={editorStyles.mealMacroInput}
                label={label}
                unit="g"
                value={food[key] == null ? '' : roundedNumberString(food[key], 2)}
                parentServings={parentServings}
                onEditPortion={actions.onEditPortion}
              />
            )
          : undefined
      }
    >
      {parentServings !== 1 && (
        <Typography variant="caption" color="text.secondary">
          Ingredient portions are for one full recipe. Nutrition details reflect the amount eaten.
        </Typography>
      )}
      <Stack
        component="section"
        aria-label={item.name + ' estimate details'}
        spacing={0.5}
        sx={{
          mt: 1,
          pt: 1,
          borderTop: '1px solid var(--atlas-border)',
          '& > dl': { borderBlockStart: 0, pt: 0 },
        }}
      >
        <Typography component="h5" variant="caption" sx={{ fontWeight: 700 }}>
          Estimate details
        </Typography>
        <NutritionSourceDetails
          label={item.name + ' source details'}
          provenanceLabel={draftFoodSourceLabel(item)}
          producer={item.producer}
          confidence={item.confidence_score}
          sources={item.sources}
        />
        {evidence?.status === 'source_backed_ai_ingredients' && (
          <Typography variant="caption">
            Official source for parent; ingredients estimated by AI.
          </Typography>
        )}
        {researchLabels[evidence?.research_status] && (
          <Typography variant="caption" role="status">
            {researchLabels[evidence.research_status]}
          </Typography>
        )}
        {evidence?.confidence && (
          <Typography variant="caption">
            Model confidence describes estimation, not source verification.
            {combinedConfidence &&
              ` Combined confidence: ${combinedConfidence} (weakest dependency).`}
          </Typography>
        )}
        {Object.entries(evidence?.nutrients || {}).map(([nutrient, coverage]) => (
          <Typography variant="caption" key={nutrient}>
            {nutrient}: {nutrientSourceLabels[coverage.status] ?? 'Unverified'}
          </Typography>
        ))}
      </Stack>
    </MealFoodRow>
  );
}
