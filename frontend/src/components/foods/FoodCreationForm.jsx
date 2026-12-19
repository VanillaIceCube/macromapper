import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  IconButton,
  InputAdornment,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import PublicIcon from '@mui/icons-material/Public';
import { useSessionGuard } from '../../hooks/authentication/useSession';
import FoodTree, { ingredientName } from './FoodTree';
import {
  foodPayload,
  draftNutrients,
  newFood,
  draftNodes,
  replaceDraft,
  validateFood,
} from '../../domain/food/foodDraft';
import { createFood } from '../../services/meals/mealApiClient';
import { NUTRIENT_FIELDS } from '../nutrition/nutritionPresentation';
import { NutritionCards } from '../nutrition/NutritionCards';
import NutrientFooter from '../nutrition/NutrientFooter';
import { IngredientSearch, SimilarFoods } from './FoodSearch';
import styles from './FoodCreationForm.module.css';

const origins = {
  generic: 'Generic',
  branded: 'Branded',
  restaurant: 'Restaurant',
  homemade: 'Homemade',
};
const units = {
  g: 'g',
  ml: 'ml',
  oz: 'oz',
  fl_oz: 'fl oz',
  cup: 'cup',
  tbsp: 'tbsp',
  tsp: 'tsp',
  item: 'item',
  serving: 'serving',
};

function FoodField({
  label,
  value,
  change,
  error,
  choices,
  decimal,
  unit,
  maxLength,
  accessibleName,
  ...props
}) {
  return (
    <TextField
      fullWidth
      size="small"
      value={value}
      label={label}
      select={Boolean(choices)}
      onChange={(event) => change(event.target.value)}
      error={Boolean(error)}
      helperText={error}
      autoComplete="off"
      slotProps={{
        inputLabel: { shrink: true },
        htmlInput: {
          'aria-label': accessibleName,
          inputMode: decimal ? 'decimal' : undefined,
          maxLength,
        },
        input: unit
          ? { endAdornment: <InputAdornment position="end">{unit}</InputAdornment> }
          : undefined,
        select: choices ? { native: true } : undefined,
      }}
      {...props}
    >
      {choices &&
        Object.entries(choices).map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
    </TextField>
  );
}

function Visibility({ food, change, disabled }) {
  const isPublic = food.visibility === 'public';
  return (
    <div className={styles.visibility}>
      <div>
        <Typography variant="h6" component="h4">
          Visibility
        </Typography>
        <Typography variant="body2" color="text.secondary" aria-live="polite" sx={{ mt: 0.5 }}>
          {isPublic ? 'Signed-in users can find and reuse it.' : 'Only you can see it.'}
        </Typography>
      </div>
      {food.origin === 'homemade' ? (
        <ToggleButtonGroup
          disabled={disabled}
          exclusive
          size="small"
          aria-label="Food visibility"
          value={food.visibility}
          onChange={(_, value) => {
            if (value) change(value);
          }}
        >
          <ToggleButton value="public">
            <PublicIcon fontSize="inherit" />
            Public
          </ToggleButton>
          <ToggleButton value="private">
            <LockOutlinedIcon fontSize="inherit" />
            Private
          </ToggleButton>
        </ToggleButtonGroup>
      ) : (
        <Typography variant="subtitle2" className={styles.inline}>
          <PublicIcon fontSize="small" /> Public
        </Typography>
      )}
    </div>
  );
}

function Ingredients({ ingredients, change, errors, onCreate, onEdit }) {
  const [adding, setAdding] = useState(false);
  return (
    <Stack spacing={1.5}>
      <div className={styles.row}>
        <Typography variant="h6" component="h4">
          Ingredients{' '}
          <Typography component="span" variant="caption" color="text.secondary">
            {ingredients.length || 'Optional'}
          </Typography>
        </Typography>
        <Button
          size="small"
          sx={{ px: 0 }}
          startIcon={adding ? null : <AddIcon />}
          onClick={() => setAdding(!adding)}
        >
          {adding ? 'Close search' : 'Add ingredient'}
        </Button>
      </div>
      {adding && (
        <IngredientSearch
          onCreate={onCreate}
          ingredients={ingredients}
          onPick={(food) => {
            change([...ingredients, { food, servings: '1' }]);
            setAdding(false);
          }}
        />
      )}
      {ingredients.map((row, index) => {
        const { food, draft, servings } = row;
        const name = ingredientName(row);
        const version = draft ?? food.current_version;
        return (
          <div key={index} className={styles.ingredient}>
            <div>
              {draft ? (
                <Button size="small" onClick={() => onEdit(index)}>
                  {name}
                </Button>
              ) : (
                <Typography variant="subtitle2">{name}</Typography>
              )}
              <Typography variant="caption" component="div" color="text.secondary">
                {[
                  (draft ?? food).producer,
                  version.serving_label ||
                    Number(version.serving_quantity) + ' ' + version.serving_unit,
                  (draft ?? food).visibility === 'private' ? 'Private' : 'Public',
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </Typography>
            </div>
            <FoodField
              decimal
              label="Servings"
              accessibleName={'Servings of ' + name}
              value={servings}
              error={errors['servings-' + index]}
              change={(value) =>
                change(
                  ingredients.map((item) => (item === row ? { ...item, servings: value } : item)),
                )
              }
            />
            <IconButton
              aria-label={'Remove ' + name + ' ingredient'}
              onClick={() => change(ingredients.filter((item) => item !== row))}
            >
              <DeleteOutlineIcon fontSize="small" />
            </IconButton>
          </div>
        );
      })}
      {errors.ingredients && <Alert severity="error">{errors.ingredients}</Alert>}
    </Stack>
  );
}

function FoodReview({ payload, inMeal, onComplete, saving }) {
  const { definition, visibility, producer, origin, name, product_code } = payload;
  const isPublic = visibility === 'public';
  return (
    <>
      <div>
        <Typography variant="h5" component="h4">
          {name}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {[origins[origin], producer, product_code].filter(Boolean).join(' · ')}
        </Typography>
      </div>
      <div>
        <Typography variant="subtitle2" sx={{ mb: 1 }}>
          One serving · {definition.serving_quantity} {units[definition.serving_unit]}{' '}
          {definition.serving_label && ' · ' + definition.serving_label}
        </Typography>
        <NutritionCards values={definition.nutrients} ariaLabel="Nutrition per serving" />
        <NutrientFooter values={definition.nutrients} label="Additional nutrients" />
      </div>
      <SimilarFoods food={payload} onUse={inMeal ? onComplete : null} disabled={saving} />
      <Box className={styles.audience} role="note">
        {isPublic ? <PublicIcon fontSize="small" /> : <LockOutlinedIcon fontSize="small" />}
        <div>
          <Typography variant="subtitle2">
            {isPublic ? 'Publish to the public catalog?' : 'Private to you'}
          </Typography>
          <Typography variant="body2">
            {isPublic
              ? 'Signed-in MacroMapper users can find and reuse this food as a community estimate.'
              : 'Only you can find and reuse this Homemade food.'}
            {isPublic && producer && ' The producer will appear as ' + producer + '.'}
            {inMeal && ' Your meal, notes and adjustments stay private.'}
          </Typography>
        </div>
      </Box>
      {inMeal && (
        <Typography variant="body2" color="text.secondary">
          Adds one serving to your draft. Save the meal separately.
        </Typography>
      )}
    </>
  );
}

function FoodTreeReview({ nodes, navigate, root, saving, onChange, published, inMeal }) {
  return (
    <>
      {' '}
      {nodes.map(({ food: item, path: where }) => {
        const data = foodPayload(item);
        return (
          <div
            key={where.join('.')}
            role="group"
            aria-label={'Review ' + item.name}
            className={styles.reviewRow}
          >
            <div className={styles.row}>
              <Typography variant="h6" component="h4">
                {item.name}
              </Typography>
              <Button size="small" onClick={() => navigate(where)} disabled={saving}>
                Edit {item.name}
              </Button>
            </div>
            <Typography variant="body2">
              {[
                origins[item.origin],
                data.producer,
                data.product_code,
                item.serving_quantity + ' ' + units[item.serving_unit],
                item.serving_label === item.serving_quantity + ' ' + units[item.serving_unit]
                  ? ''
                  : item.serving_label,
              ]
                .filter(Boolean)
                .join(' · ')}
            </Typography>
            {item.ingredients.length > 0 && (
              <Typography variant="body2" color="text.secondary">
                {item.ingredients
                  .map((row) => row.servings + ' × ' + ingredientName(row))
                  .join(' · ')}
              </Typography>
            )}
            <NutritionCards
              values={data.definition.nutrients}
              ariaLabel={item.name + ' nutrition'}
            />
            <Visibility
              food={item}
              disabled={saving}
              change={(value) =>
                onChange(replaceDraft(root, where, { ...item, visibility: value }))
              }
            />
            {validateFood(item).ingredients && (
              <Alert severity="error">{validateFood(item).ingredients}</Alert>
            )}
          </div>
        );
      })}
      <Alert severity="info">
        {published
          ? published + ' public · ' + (nodes.length - published) + ' private. '
          : 'All foods stay private. '}
        {inMeal
          ? 'Only ' + root.name + ' goes into your draft. Your meal stays private.'
          : 'Save these foods together.'}
      </Alert>
    </>
  );
}
export default function FoodCreationForm({
  inMeal,
  food: root,
  onChange,
  saving,
  onSavingChange,
  onCancel,
  onComplete,
}) {
  const [path, setPath] = useState([]);
  const nodes = useMemo(() => draftNodes(root), [root]);
  const tree = nodes.length > 1;
  const food = path.reduce((parent, index) => parent.ingredients[index].draft, root);
  const nested = path.length > 0;
  const [more, setMore] = useState(false);
  const [review, setReview] = useState(false);
  const [checked, setChecked] = useState(false);
  const [failure, setFailure] = useState('');
  const topRef = useRef(null);
  const current = useSessionGuard();
  const isPublic = food.visibility === 'public';
  const homemade = food.origin === 'homemade';
  const recipe = food.ingredients.length > 0;
  const nutrients = draftNutrients(food);
  const errors = checked ? validateFood(food) : {};

  const published = nodes.filter((node) => node.food.visibility === 'public').length;
  const treeLabel =
    (published
      ? 'Publish ' +
        published +
        (published < nodes.length ? ' & save ' + (nodes.length - published) + ' privately' : '')
      : 'Save ' + nodes.length + ' privately') + (inMeal ? ' & add to meal' : '');
  useEffect(() => {
    topRef.current?.scrollIntoView?.({ block: 'nearest' });
  }, [review, path]);

  function navigate(next, invalid = false) {
    setPath(next);
    setReview(false);
    setMore(invalid);
    setChecked(invalid);
    setFailure('');
  }

  function update(key, value) {
    const changes = { [key]: value };
    if (key === 'origin') {
      changes.producer = '';
      changes.visibility = 'public';
    }
    onChange(replaceDraft(root, path, { ...food, ...changes }));
  }

  function createIngredient(name) {
    update('ingredients', [...food.ingredients, { draft: newFood(name), servings: '1' }]);
    navigate([...path, food.ingredients.length]);
  }

  function cancelChild() {
    const parentPath = path.slice(0, -1);
    const parent = parentPath.reduce((node, index) => node.ingredients[index].draft, root);
    onChange(
      replaceDraft(root, parentPath, {
        ...parent,
        ingredients: parent.ingredients.filter((_, index) => index !== path.at(-1)),
      }),
    );
    navigate(parentPath);
  }

  function field(key, label, props) {
    return (
      <FoodField
        label={label}
        value={food[key]}
        change={(value) => update(key, value)}
        error={errors[key]}
        {...props}
      />
    );
  }

  function reviewTree() {
    const invalid = nodes.find((node) => Object.keys(validateFood(node.food)).length);
    if (invalid) {
      navigate(invalid.path, true);
      return;
    }
    setPath([]);
    setReview(true);
  }

  function reviewFood() {
    const problems = validateFood(food);
    setChecked(true);
    if (Object.keys(problems).length) {
      if (NUTRIENT_FIELDS.some((field) => !field.primary && problems[field.key])) setMore(true);
      requestAnimationFrame(() =>
        topRef.current?.parentElement
          ?.querySelector('[aria-invalid=true], [role=alert]')
          ?.scrollIntoView?.({ block: 'nearest' }),
      );
      return;
    }
    if (nested) navigate(path.slice(0, -1));
    else reviewTree();
  }

  async function save() {
    if (!current() || saving || !review) return;
    onSavingChange(true);
    setFailure('');
    try {
      const saved = await createFood(foodPayload(root));
      if (current()) onComplete(saved, false);
    } catch (error) {
      if (current()) {
        onSavingChange(false);
        setFailure(error.message);
      }
    }
  }

  const submitLabel = tree
    ? treeLabel
    : isPublic
      ? inMeal
        ? 'Publish & add'
        : 'Publish food'
      : inMeal
        ? 'Save & add'
        : 'Save privately';
  return (
    <div data-food-tree={tree || undefined} className={tree ? styles.workspace : undefined}>
      {tree && !review && (
        <FoodTree
          root={root}
          active={food}
          path={path}
          onChange={onChange}
          navigate={navigate}
          onReview={reviewTree}
          inMeal={inMeal}
        />
      )}
      <section className={styles.form} aria-label="Create food">
        <div ref={topRef} className={styles.row}>
          <Typography variant="h5" component="h3">
            {review
              ? tree
                ? 'Review foods'
                : 'Review food'
              : nested
                ? 'Create ingredient'
                : 'Create food'}
          </Typography>
          <Button
            size="small"
            sx={{ px: 0 }}
            disabled={saving}
            startIcon={<ArrowBackIcon />}
            onClick={nested ? () => navigate(path.slice(0, -1)) : onCancel}
          >
            {nested ? 'Back' : inMeal ? 'Food catalog' : 'My Foods'}
          </Button>
        </div>
        {review ? (
          <>
            {tree ? (
              <FoodTreeReview
                nodes={nodes}
                navigate={navigate}
                root={root}
                saving={saving}
                onChange={onChange}
                published={published}
                inMeal={inMeal}
              />
            ) : (
              <>
                <FoodReview
                  payload={foodPayload(root)}
                  inMeal={inMeal}
                  onComplete={onComplete}
                  saving={saving}
                />
                {recipe && (
                  <Typography variant="body2">
                    Ingredients per serving ·{' '}
                    {food.ingredients
                      .map((row) => ingredientName(row) + ' × ' + row.servings)
                      .join(' · ')}
                  </Typography>
                )}
              </>
            )}
            {failure && <Alert severity="error">{failure}</Alert>}
            <div className={styles.row}>
              <Button
                disabled={saving}
                onClick={() => {
                  setReview(false);
                  setFailure('');
                }}
              >
                Edit food
              </Button>
              <Button
                disabled={
                  saving ||
                  (tree && nodes.some((node) => Object.keys(validateFood(node.food)).length))
                }
                variant="contained"
                startIcon={published ? <PublicIcon /> : <LockOutlinedIcon />}
                onClick={save}
              >
                {saving ? 'Saving…' : submitLabel}
              </Button>
            </div>
          </>
        ) : (
          <>
            <div className={styles.identity}>
              {field('name', 'Food name', { maxLength: 200 })}
              {field('origin', 'Origin', { choices: origins })}
            </div>
            {isPublic &&
              food.origin !== 'generic' &&
              field('producer', homemade ? 'Producer (optional)' : 'Producer', {
                maxLength: 160,
                placeholder: homemade
                  ? 'Name to show publicly'
                  : food.origin === 'restaurant'
                    ? 'Restaurant name'
                    : 'Brand name',
              })}
            {!homemade &&
              field('product_code', 'Product code (optional)', {
                maxLength: 160,
                placeholder: 'e.g. 0012648',
              })}
            {!tree && (
              <Typography variant="h6" component="h4">
                Serving size
              </Typography>
            )}
            <div className={styles.serving}>
              {field('serving_quantity', 'Quantity', { decimal: true })}
              {field('serving_unit', 'Unit', { choices: units })}
              {field('serving_label', 'Serving label', {
                maxLength: 120,
                placeholder: 'e.g. ½ cup',
              })}
            </div>
            <Ingredients
              key={path.join('.')}
              onCreate={path.length < 9 ? createIngredient : undefined}
              onEdit={(index) => navigate([...path, index])}
              ingredients={food.ingredients}
              change={(rows) => update('ingredients', rows)}
              errors={errors}
            />
            <div className={styles.row}>
              <Typography variant="h6" component="h4">
                {recipe ? 'Calculated per serving' : 'Nutrition per serving'}
              </Typography>
              <Button
                size="small"
                sx={{ px: 0 }}
                aria-expanded={more}
                onClick={() => setMore(!more)}
                endIcon={<ExpandMoreIcon sx={{ transform: more ? 'rotate(180deg)' : undefined }} />}
              >
                {more ? 'Fewer' : 'More'} nutrients
              </Button>
            </div>
            {recipe ? (
              <>
                <NutritionCards values={nutrients} ariaLabel="Nutrition per serving" />
                {more && <NutrientFooter values={nutrients} label="Additional nutrients" />}
              </>
            ) : (
              <div className={styles.nutrients}>
                {NUTRIENT_FIELDS.filter(({ primary }) => more || primary).map(
                  ({ key, label, unit, color }) => (
                    <FoodField
                      key={key}
                      decimal
                      label={
                        <span className={styles.inline}>
                          {color && (
                            <span style={{ backgroundColor: color }} className={styles.dot} />
                          )}
                          {label}
                        </span>
                      }
                      value={nutrients[key] ?? ''}
                      unit={unit}
                      error={errors[key]}
                      change={(value) => update('nutrients', { ...food.nutrients, [key]: value })}
                    />
                  ),
                )}
              </div>
            )}
            {errors.nutrients && <Alert severity="error">{errors.nutrients}</Alert>}
            <Visibility food={food} change={(value) => update('visibility', value)} />
            <div className={styles.row}>
              {nested ? (
                <Button onClick={cancelChild}>Remove ingredient</Button>
              ) : (
                <Button onClick={onCancel}>Cancel</Button>
              )}
              <Button variant="contained" onClick={reviewFood} endIcon={<ArrowForwardIcon />}>
                {nested ? 'Done' : tree ? 'Review foods' : 'Review food'}
              </Button>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
