import { Button, Chip, TextField, Typography } from '@mui/material';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import { draftNutrients, replaceDraft } from '../../domain/food/foodDraft';
import { NutritionCards } from '../nutrition/NutritionCards';
import { formatNutritionAmount } from '../../utils/nutritionFormatting';
import styles from './FoodCreationForm.module.css';

export function ingredientName(row) {
  return (row.draft ?? row.food).name.trim() || 'New ingredient';
}

function TreeBranch({ food, path, active, navigate, change }) {
  const selected = food === active;
  const name = food.name.trim() || (path.length ? 'New ingredient' : 'New food');
  const calories = draftNutrients(food).calories;
  function portion(index, value) {
    const ingredients = food.ingredients.slice();
    ingredients[index] = { ...ingredients[index], servings: value };
    change(path, { ...food, ingredients });
  }
  return (
    <div className={styles.branch}>
      <Button
        className={styles.branchName}
        aria-current={selected ? 'true' : undefined}
        onClick={() => navigate(path)}
        aria-label={'Edit ' + name}
      >
        {selected && <EditOutlinedIcon fontSize="small" />}
        <span>{name}</span>
        <Typography component="span" variant="caption">
          {calories == null || calories === ''
            ? 'Draft'
            : formatNutritionAmount(calories) + ' kcal'}
        </Typography>
      </Button>
      {food.ingredients.map((row, index) =>
        row.draft ? (
          <TreeBranch
            key={index}
            food={row.draft}
            path={[...path, index]}
            active={active}
            navigate={navigate}
            change={change}
          />
        ) : (
          <div key={index} className={styles.leaf}>
            <Typography variant="body2">{row.food.name}</Typography>
            {selected ? (
              <Typography variant="caption">× {row.servings}</Typography>
            ) : (
              <TextField
                size="small"
                value={row.servings}
                onChange={(event) => portion(index, event.target.value)}
                slotProps={{
                  htmlInput: { 'aria-label': 'Servings of ' + row.food.name, inputMode: 'decimal' },
                }}
              />
            )}
          </div>
        ),
      )}
    </div>
  );
}

export default function FoodTree({ root, active, path, onChange, navigate, onReview, inMeal }) {
  const totals = draftNutrients(root);
  const chain = [root];
  for (const index of path) chain.push(chain.at(-1).ingredients[index].draft);
  return (
    <nav aria-label="Food tree" className={styles.tree}>
      <div className={styles.treeDesktop}>
        <div className={styles.row}>
          <Typography component="h3" variant="h5">
            Ingredients
          </Typography>
          <Chip label="Draft" size="small" />
        </div>
        <TreeBranch
          food={root}
          path={[]}
          active={active}
          navigate={navigate}
          change={(where, value) => onChange(replaceDraft(root, where, value))}
        />
        <NutritionCards values={totals} ariaLabel="Whole food nutrition" />
        <div className={styles.row}>
          {active !== root && <Button onClick={() => navigate([])}>Edit food</Button>}
          {active !== root && <Button onClick={onReview}>Review foods</Button>}
        </div>
        <Typography variant="body2" color="text.secondary">
          {inMeal ? 'Only the finished food goes into your meal. ' : ''}Nothing is saved until you
          confirm.
        </Typography>
      </div>
      <div className={styles.trail}>
        {chain.map((item, index) => (
          <Button
            key={index}
            size="small"
            onClick={() => navigate(path.slice(0, index))}
            aria-current={item === active ? 'true' : undefined}
          >
            {index > 0 && '↳ '}
            {item.name.trim() || (index ? 'New ingredient' : 'New food')}
            <span>
              {draftNutrients(item).calories
                ? formatNutritionAmount(draftNutrients(item).calories) + ' kcal'
                : 'Draft'}
            </span>
          </Button>
        ))}
      </div>
    </nav>
  );
}
