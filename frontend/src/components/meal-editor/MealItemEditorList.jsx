import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import AddIcon from '@mui/icons-material/Add';
import RemoveIcon from '@mui/icons-material/Remove';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import ExpandLessIcon from '@mui/icons-material/ExpandLess';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined';
import MoreVertIcon from '@mui/icons-material/MoreVert';
import {
  Box,
  Button,
  ButtonBase,
  Chip,
  Collapse,
  IconButton,
  InputBase,
  Link,
  Menu,
  MenuItem,
  Paper,
  Stack,
  Select,
  Typography,
} from '@mui/material';
import { useId, useState } from 'react';
import {
  displayedPortionOptions,
  portionOptionLabel,
  roundedNumberString,
  selectedPortion,
  servingAmountValue,
} from '../../domain/meal-item';
import { NutritionCards } from '../nutrition/NutritionCards';
import MacroCalorieBar from '../nutrition/MacroCalorieBar';
import MacroLegend from '../nutrition/MacroLegend';
import { draftFoodSource } from '../nutrition/nutritionPresentation';
import {
  draftItemContributions,
  MACRO_CALORIE_FIELDS,
  percentageOf,
  servingsValue,
} from '../../domain/nutrition';
import { formatNutritionAmount, formatNutritionShare } from '../../utils/nutritionFormatting';

const researchLabels = {
  no_source_found: 'No matching nutrition source found',
  failed: 'Nutrition source retrieval failed',
  not_attempted: 'Nutrition research was not completed',
  not_recorded: 'Legacy evidence coverage was not recorded',
};

export default function MealItemEditorList({
  items,
  mealTotals,
  parentServings = 1,
  nested = false,
  ...actions
}) {
  return draftItemContributions(items, mealTotals.calories, parentServings).map((food) => (
    <MealItemEditorRow
      key={food.item.key}
      food={food}
      mealTotals={mealTotals}
      parentServings={parentServings}
      nested={nested}
      {...actions}
    />
  ));
}

function MealItemEditorRow({
  food,
  mealTotals,
  parentServings,
  nested,
  onServings,
  onPortionChange,
  onNutrientChange,
  onRemove,
}) {
  const { item, portionValues } = food;
  const breakdownId = useId();
  const [foodOpen, setFoodOpen] = useState(false);
  const [componentsOpen, setComponentsOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [nutritionEditing, setNutritionEditing] = useState(false);
  const [actionsAnchorEl, setActionsAnchorEl] = useState(null);
  const source = draftFoodSource(item);
  const options = displayedPortionOptions(item);
  const activePortion = selectedPortion(item);
  const hasDetails =
    item.confidence_score != null ||
    item.provider_name ||
    Boolean(item.sources?.length) ||
    Boolean(item.evidence);
  const amount = servingAmountValue(item);
  const stepQuantity = (step) => {
    const next = Number(amount || 0) + step;
    if (next <= 0) onRemove(item.key);
    else onServings(item.key, roundedNumberString(next), item);
  };

  return (
    <Paper
      elevation={0}
      className="meal-item-entry"
      sx={{
        minWidth: 0,
        bgcolor: 'transparent',
        borderRadius: 0,
        borderBottom: '1px solid var(--atlas-border)',
        py: 0.75,
        ...(nested && { borderLeft: '2px solid var(--atlas-border)', pl: 1 }),
      }}
    >
      <Box>
        <Box className="meal-item-row">
          <Box className="meal-item-description" sx={{ minWidth: 0 }}>
            <ButtonBase
              className="meal-item-name"
              aria-label={`${foodOpen ? 'Hide' : 'Show'} macro breakdown for ${item.name}`}
              aria-expanded={foodOpen}
              aria-controls={breakdownId}
              onClick={() => setFoodOpen((open) => !open)}
            >
              <ChevronRightIcon fontSize="inherit" />
              <Typography
                component="span"
                variant="body2"
                sx={{ fontWeight: 750, lineHeight: 1.35, overflowWrap: 'anywhere' }}
              >
                {item.name}
              </Typography>
            </ButtonBase>
            <Stack
              direction="row"
              className="meal-item-serving"
              spacing={0.6}
              useFlexGap
              sx={{ alignItems: 'center', flexWrap: 'wrap', color: 'text.secondary' }}
            >
              {options.length > 1 ? (
                <Select
                  size="small"
                  variant="standard"
                  disableUnderline
                  value={activePortion.key}
                  inputProps={{ 'aria-label': 'Unit' }}
                  onChange={(event) => onPortionChange(item.key, event.target.value)}
                  sx={{
                    minWidth: 0,
                    maxWidth: '100%',
                    fontSize: '.8125rem',
                    color: 'inherit',
                    '& .MuiSelect-select': {
                      minHeight: 44,
                      display: 'flex',
                      alignItems: 'center',
                      py: 0,
                    },
                  }}
                >
                  {options.map((option) => (
                    <MenuItem key={option.key || option.label} value={option.key || 'base'}>
                      {portionOptionLabel(option)}
                    </MenuItem>
                  ))}
                </Select>
              ) : (
                <Typography variant="caption" sx={{ overflowWrap: 'anywhere' }}>
                  {portionOptionLabel(activePortion)}
                </Typography>
              )}
              <Typography variant="caption" aria-hidden>
                ·
              </Typography>
              <Typography
                component="span"
                variant="caption"
                className="numeric-data"
                aria-label={`${item.name} calories`}
              >
                <span>{formatNutritionAmount(portionValues.calories)}</span> kcal
              </Typography>
              {food.percentage != null && (
                <Typography
                  component="span"
                  variant="caption"
                  className="numeric-data meal-item-share"
                  aria-label={`${formatNutritionShare(food.percentage)} of meal calories`}
                >
                  {formatNutritionShare(food.percentage)}
                </Typography>
              )}
            </Stack>
          </Box>
          <Box role="group" aria-label={`Portion of ${item.name}`} className="meal-quantity">
            <IconButton
              size="small"
              aria-label={`Decrease servings of ${item.name}`}
              onClick={() => stepQuantity(-0.5)}
              disabled={!(Number(amount) > 0)}
            >
              <RemoveIcon fontSize="inherit" />
            </IconButton>
            <InputBase
              type="number"
              value={amount}
              onChange={(event) => onServings(item.key, event.target.value, item)}
              slotProps={{
                input: { min: 0, step: 'any', 'aria-label': 'Count', inputMode: 'decimal' },
              }}
            />
            <IconButton
              size="small"
              aria-label={`Increase servings of ${item.name}`}
              onClick={() => stepQuantity(0.5)}
            >
              <AddIcon fontSize="inherit" />
            </IconButton>
          </Box>
          <Stack direction="row" className="meal-item-actions">
            <IconButton
              size="small"
              aria-label={`More actions for ${item.name}`}
              aria-haspopup="menu"
              aria-expanded={Boolean(actionsAnchorEl)}
              onClick={(event) => setActionsAnchorEl(event.currentTarget)}
            >
              <MoreVertIcon fontSize="small" />
            </IconButton>
            <Menu
              anchorEl={actionsAnchorEl}
              open={Boolean(actionsAnchorEl)}
              onClose={() => setActionsAnchorEl(null)}
              slotProps={{ list: { 'aria-label': `Actions for ${item.name}` } }}
            >
              {hasDetails && (
                <MenuItem
                  aria-label={`${detailsOpen ? 'Hide' : 'Show'} estimate details for ${item.name}`}
                  onClick={() => {
                    setDetailsOpen((current) => !current);
                    setActionsAnchorEl(null);
                  }}
                >
                  <InfoOutlinedIcon fontSize="small" sx={{ mr: 1.25 }} />
                  {detailsOpen ? 'Hide details' : 'Estimate details'}
                </MenuItem>
              )}
              <MenuItem
                aria-label={`${nutritionEditing ? 'Finish editing' : 'Edit'} nutrition for ${item.name}`}
                selected={nutritionEditing}
                onClick={() => {
                  setNutritionEditing((current) => !current);
                  setActionsAnchorEl(null);
                }}
              >
                <EditOutlinedIcon fontSize="small" sx={{ mr: 1.25 }} />
                {nutritionEditing ? 'Finish editing' : 'Edit nutrition'}
              </MenuItem>
              <MenuItem
                aria-label={`remove ${item.name}`}
                onClick={() => {
                  setActionsAnchorEl(null);
                  onRemove(item.key);
                }}
                sx={{ color: 'error.main' }}
              >
                <DeleteOutlineIcon fontSize="small" sx={{ mr: 1.25 }} />
                Remove
              </MenuItem>
            </Menu>
          </Stack>
        </Box>
        <MacroCalorieBar
          name={item.name}
          values={food}
          widthPercentage={food.relativeBarWidth}
          height={5}
        />
        <div id={breakdownId}>
          <Collapse in={foodOpen} unmountOnExit>
            <div
              className="meal-item-macros"
              role="group"
              aria-label={`${item.name} share of meal macros`}
            >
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
          </Collapse>
        </div>
        {nutritionEditing && (
          <Box sx={{ py: 1 }}>
            <NutritionCards
              values={portionValues}
              ariaLabel={`${item.name} macro values`}
              itemName={item.name}
              editableNutrientKeys={item.components?.length ? ['calories'] : undefined}
              compact
              onNutrientChange={(key, value) => onNutrientChange(item.key, key, value)}
            />
          </Box>
        )}
        {!!item.components?.length && (
          <Button
            size="small"
            color="inherit"
            aria-label={`${componentsOpen ? 'Collapse' : 'Expand'} components for ${item.name}`}
            aria-expanded={componentsOpen}
            endIcon={componentsOpen ? <ExpandLessIcon /> : <ExpandMoreIcon />}
            onClick={() => setComponentsOpen((current) => !current)}
            sx={{ px: 0.5, color: 'text.secondary' }}
          >
            {item.components.length} {item.components.length === 1 ? 'ingredient' : 'ingredients'}
          </Button>
        )}
        {hasDetails && (
          <Collapse in={detailsOpen} unmountOnExit>
            <Paper
              role="region"
              aria-label={`${item.name} estimate details`}
              elevation={0}
              sx={{ mt: 0.5, p: 0.75, border: '1px solid var(--atlas-border)' }}
            >
              <Stack
                direction="row"
                spacing={0.75}
                useFlexGap
                sx={{
                  flexWrap: 'wrap',
                  mt: 0.25,
                }}
              >
                {item.provider_name && (
                  <Chip size="small" label={item.provider_name} variant="outlined" />
                )}
                <Chip size="small" label={source.label} color={source.color} variant="outlined" />
                {item.confidence_score != null && (
                  <Chip
                    size="small"
                    label={`${Math.round(Number(item.confidence_score) * 100)}% Confidence`}
                    variant="outlined"
                  />
                )}
              </Stack>
              {item.evidence?.status === 'source_backed_ai_components' && (
                <Typography variant="caption">
                  Official source for parent; components estimated by AI.
                </Typography>
              )}
              {researchLabels[item.evidence?.research_status] && (
                <Typography variant="caption" role="status">
                  {researchLabels[item.evidence.research_status]}
                </Typography>
              )}
              {item.evidence?.confidence && (
                <Typography variant="caption">
                  Model confidence describes estimation, not source verification.
                  {item.evidence.confidence.combined != null &&
                    ` Combined confidence: ${Math.round(item.evidence.confidence.combined * 100)}% (weakest dependency).`}
                </Typography>
              )}
              {Object.entries(item.evidence?.nutrients || {}).map(([nutrient, coverage]) => (
                <Typography variant="caption" key={nutrient}>
                  {nutrient}:{' '}
                  {coverage.status === 'official_verified'
                    ? 'Official source verified'
                    : 'Estimated; not source verified'}
                </Typography>
              ))}
              {!!item.sources?.length && (
                <Stack component="ul" spacing={0.25} sx={{ my: 0.5, pl: 2.25 }}>
                  {item.sources.map((entry) => (
                    <Typography component="li" variant="caption" key={entry.url}>
                      <Link href={entry.url} target="_blank" rel="noopener noreferrer">
                        {entry.title}
                      </Link>
                      {entry.is_official ? ' · Official Source' : ''}
                    </Typography>
                  ))}
                </Stack>
              )}
            </Paper>
          </Collapse>
        )}
        {!!item.components?.length && (
          <Collapse in={componentsOpen} unmountOnExit>
            <Stack spacing={0.75} sx={{ mt: 0.85 }}>
              <Typography variant="caption" sx={{ color: 'var(--muted-text)' }}>
                Ingredients shown per full portion; totals above reflect the amount eaten.
              </Typography>
              <MealItemEditorList
                items={item.components}
                mealTotals={mealTotals}
                parentServings={parentServings * servingsValue(item)}
                nested
                onServings={onServings}
                onPortionChange={onPortionChange}
                onNutrientChange={onNutrientChange}
                onRemove={onRemove}
              />
            </Stack>
          </Collapse>
        )}
      </Box>
    </Paper>
  );
}
