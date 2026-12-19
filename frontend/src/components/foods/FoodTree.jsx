import { useState } from 'react';
import { Alert, Button, ButtonBase, Chip, IconButton, TextField, Typography } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import LayersOutlinedIcon from '@mui/icons-material/LayersOutlined';
import RemoveIcon from '@mui/icons-material/Remove';
import {
  draftNutrients,
  recipeNutrition,
  replaceDraft,
  validateFood,
} from '../../domain/food/foodDraft';
import { scaleCalorieContributions } from '../../domain/nutrition';
import { formatNutritionAmount } from '../../utils/nutritionFormatting';
import MacroCalorieBar from '../nutrition/MacroCalorieBar';
import MacroLegend from '../nutrition/MacroLegend';
import { IngredientSearch } from './FoodSearch';
import styles from './FoodTree.module.css';

export function ingredientName(row) {
  return (row.draft ?? row.food).name.trim() || 'New ingredient';
}

function calories(value) {
  return value == null || value === '' ? '-' : formatNutritionAmount(value) + ' kcal';
}

function IngredientCard({ row, nutrition, selected, select, open, error }) {
  const { food, draft, servings } = row;
  const name = ingredientName(row);
  const item = draft ?? food;
  const version = draft ?? food.current_version;
  const count = draft?.ingredients.length;
  const portion =
    version.serving_label?.trim() || [version.serving_quantity, version.serving_unit].join(' ');
  return (
    <div className={styles.card} data-selected={selected}>
      <div className={styles.ingredient}>
        <ButtonBase
          className={styles.pick}
          aria-label={'Adjust ' + name}
          aria-pressed={selected}
          onClick={select}
        >
          <span>
            <Typography component="span" variant="subtitle2">
              {name}
            </Typography>
            <Typography component="span" variant="caption" color="text.secondary">
              {[
                item.producer,
                (servings || '-') + ' × ' + portion,
                item.visibility === 'private' ? 'Private' : 'Public',
              ]
                .filter(Boolean)
                .join(' · ')}
            </Typography>
            {error && !selected && (
              <Typography component="span" variant="caption" color="error">
                {error}
              </Typography>
            )}
          </span>
          <span className={styles.calories}>{calories(nutrition.calories)}</span>
        </ButtonBase>
        <div className={styles.bar}>
          <MacroCalorieBar
            name={name}
            values={nutrition}
            widthPercentage={nutrition.relativeBarWidth}
            height={5}
          />
        </div>
      </div>
      {draft && (
        <ButtonBase className={styles.open} aria-label={'Open ' + name} onClick={open}>
          {count ? count + (count === 1 ? ' ingredient' : ' ingredients') : 'Edit ingredient'}
          <ChevronRightIcon fontSize="small" />
        </ButtonBase>
      )}
    </div>
  );
}

function ServingEditor({ row, parent, change, remove, error }) {
  const name = ingredientName(row);
  const value = Number(row.servings);
  const step = (delta) => change(String(Number((value + delta).toFixed(4))));
  return (
    <div className={styles.editor}>
      <div>
        <Typography variant="h6" component="h4">
          {name}
        </Typography>
        <Typography variant="caption" color="text.secondary">
          Servings in {parent}
        </Typography>
      </div>
      <div className={styles.controls}>
        <div className={styles.step}>
          <IconButton
            aria-label={'Decrease servings of ' + name}
            disabled={!(value > 0.5)}
            onClick={() => step(-0.5)}
          >
            <RemoveIcon fontSize="small" />
          </IconButton>
          <TextField
            size="small"
            value={row.servings}
            autoComplete="off"
            error={Boolean(error)}
            helperText={error}
            onChange={(event) => change(event.target.value)}
            slotProps={{ htmlInput: { 'aria-label': 'Servings of ' + name, inputMode: 'decimal' } }}
          />
          <IconButton
            aria-label={'Increase servings of ' + name}
            disabled={!(value >= 0 && value < 999999.5)}
            onClick={() => step(0.5)}
          >
            <AddIcon fontSize="small" />
          </IconButton>
        </div>
        {remove && (
          <IconButton aria-label={'Remove ' + name + ' ingredient'} onClick={remove}>
            <DeleteOutlineIcon fontSize="small" />
          </IconButton>
        )}
      </div>
    </div>
  );
}

export default function FoodTree({
  root,
  path,
  tree,
  navigate,
  onChange,
  onCreate,
  errors,
  onEdit,
  headingRef,
}) {
  const [adding, setAdding] = useState(false);
  const chain = [root];
  for (const index of path) chain.push(chain.at(-1).ingredients[index].draft);
  const active = chain.at(-1);
  const rows = active.ingredients;
  const contributions = scaleCalorieContributions(rows.map((item) => recipeNutrition([item])));
  const [selection, setSelection] = useState(rows.length - 1);
  const currentName = active.name.trim() || (path.length ? 'New ingredient' : 'New food');
  const rootName = root.name.trim() || 'New food';
  const totals = tree ? draftNutrients(root) : null;
  const nested = path.length > 0;
  const editingParent = selection === -1 && nested;
  const parent = editingParent ? chain.at(-2) : active;
  const index = editingParent ? path.at(-1) : selection;
  const row = parent.ingredients[index];

  function update(ingredients) {
    onChange(replaceDraft(root, path, { ...active, ingredients }));
  }
  function changeServings(servings) {
    const ingredients = parent.ingredients.map((item, i) =>
      i === index ? { ...item, servings } : item,
    );
    onChange(
      replaceDraft(root, editingParent ? path.slice(0, -1) : path, { ...parent, ingredients }),
    );
  }
  function remove() {
    update(rows.filter((_, i) => i !== selection));
    setSelection(Math.min(selection, rows.length - 2));
  }

  return (
    <div className={tree ? styles.panel : styles.inline}>
      <div ref={headingRef} className={styles.heading}>
        {tree && <LayersOutlinedIcon className={styles.layers} />}
        <Typography variant="h6" component="h4">
          Ingredients
        </Typography>
        {tree && <Chip size="small" label="Draft" />}
        <Button
          size="small"
          startIcon={adding ? null : <AddIcon />}
          onClick={() => setAdding(!adding)}
        >
          {adding ? 'Close search' : 'Add ingredient'}
        </Button>
      </div>
      {tree && (
        <nav className={styles.trail} aria-label="Recipe trail">
          {nested && (
            <div className={styles.parents}>
              {chain.slice(0, -1).map((food, i) => {
                const name = food.name.trim() || (i ? 'New ingredient' : 'New food');
                return (
                  <span key={i}>
                    <Button size="small" onClick={() => navigate(path.slice(0, i))}>
                      {name}
                    </Button>
                    <ChevronRightIcon fontSize="small" />
                  </span>
                );
              })}
            </div>
          )}
          <ButtonBase
            className={styles.current}
            aria-current="true"
            onClick={() => {
              if (nested) setSelection(-1);
              onEdit();
            }}
          >
            <Typography variant="h6" component="span">
              {currentName} <EditOutlinedIcon fontSize="inherit" />
            </Typography>
            <span className={styles.calories}>{calories(draftNutrients(active).calories)}</span>
          </ButtonBase>
        </nav>
      )}
      {adding && (
        <IngredientSearch
          ingredients={rows}
          onCreate={onCreate}
          onPick={(food) => {
            setSelection(rows.length);
            update([...rows, { food, servings: '1' }]);
            setAdding(false);
          }}
        />
      )}
      {rows.map((item, i) => (
        <IngredientCard
          key={i}
          row={item}
          nutrition={contributions[i]}
          selected={selection === i}
          select={() => setSelection(i)}
          open={() => navigate([...path, i])}
          error={errors['servings-' + i]}
        />
      ))}
      {errors.ingredients && <Alert severity="error">{errors.ingredients}</Alert>}
      {(row || tree) && (
        <div className={styles.summary}>
          {row && (
            <ServingEditor
              row={row}
              parent={parent.name.trim() || 'New food'}
              change={changeServings}
              remove={editingParent ? null : remove}
              error={(editingParent ? validateFood(parent) : errors)['servings-' + index]}
            />
          )}
          {tree && (
            <div className={styles.totals} aria-label="Whole food nutrition">
              <div className={styles.total}>
                <Typography variant="subtitle2">{rootName}</Typography>
                <span className={styles.calories} aria-live="polite">
                  {calories(totals.calories)}
                </span>
              </div>
              <MacroCalorieBar name={rootName} values={totals} height={7} />
              <MacroLegend values={totals} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
