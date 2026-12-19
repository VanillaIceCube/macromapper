import { useEffect, useState } from 'react';
import { Alert, Autocomplete, Button, Stack, TextField, Typography } from '@mui/material';
import { searchFoods } from '../../services/meals/mealApiClient';
import { formatNutritionAmount } from '../../utils/nutritionFormatting';

const retryAlert = {
  alignItems: 'center',
  '& .MuiAlert-action': { pt: 0, pl: 1 },
};

function foodLabel(food) {
  const version = food.current_version;
  const serving =
    version.serving_label ||
    formatNutritionAmount(version.serving_quantity) + ' ' + version.serving_unit;
  const calories = version.nutrients?.find((nutrient) => nutrient.key === 'calories')?.amount;
  return [
    food.name,
    food.producer,
    serving,
    calories != null && formatNutritionAmount(calories) + ' kcal',
    food.visibility === 'private' ? 'Private' : 'Public',
  ]
    .filter(Boolean)
    .join(' · ');
}

function useFoodSearch(query, visibility) {
  const [results, setResults] = useState(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let active = true;
    setResults(null);
    const timer = setTimeout(async () => {
      try {
        const foods = await searchFoods(query, {
          visibility,
          ordering: query ? 'relevance,name,id' : '-created_at,-id',
          limit: 10,
        });
        if (active) setResults({ foods: foods.filter((food) => food.current_version) });
      } catch {
        if (active) setResults({ error: true, foods: [] });
      }
    }, 200);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query, visibility, retry]);
  return { results, retry: () => setRetry((n) => n + 1) };
}

export function IngredientSearch({ ingredients, onPick, onCreate }) {
  const [query, setQuery] = useState('');
  const { results, retry } = useFoodSearch(query.trim());
  const options = (results?.foods || []).filter(
    (food) => !ingredients.some((row) => row.food?.id === food.id),
  );
  return (
    <Stack spacing={1}>
      {onCreate ? (
        <Button variant="outlined" onClick={() => onCreate(query.trim())}>
          Create ingredient
        </Button>
      ) : (
        <Typography variant="body2">At the deepest level, choose an existing food.</Typography>
      )}
      <Autocomplete
        size="small"
        openOnFocus
        clearOnBlur={false}
        loading={!results}
        value={null}
        inputValue={query}
        onInputChange={(_, value) => setQuery(value)}
        options={options}
        getOptionLabel={foodLabel}
        getOptionKey={(food) => food.id}
        filterOptions={(items) => items}
        noOptionsText="No other foods found"
        onChange={(_, food) => {
          if (food) onPick(food);
        }}
        renderInput={(params) => <TextField {...params} label="Find an ingredient" />}
      />
      {results?.error && (
        <Alert severity="error" sx={retryAlert} action={<Button onClick={retry}>Retry</Button>}>
          Could not find ingredients.
        </Alert>
      )}
    </Stack>
  );
}

export function SimilarFoods({ food, onUse, disabled }) {
  const { results, retry } = useFoodSearch(food.name.trim(), food.visibility);
  if (!results)
    return (
      <Typography variant="body2" role="status">
        Checking the catalog…
      </Typography>
    );
  if (results.error)
    return (
      <Alert
        severity="warning"
        sx={retryAlert}
        action={
          <Button disabled={disabled} onClick={retry}>
            Retry
          </Button>
        }
      >
        Could not check for similar foods.
      </Alert>
    );
  if (!results.foods.length) return null;
  return (
    <Stack
      spacing={1}
      sx={{
        p: 1.5,
        border: '1px solid var(--atlas-border)',
        borderRadius: 'var(--atlas-radius-surface)',
      }}
    >
      <Typography variant="subtitle2">Similar foods in the catalog</Typography>
      {results.foods.slice(0, 3).map((item) => (
        <div key={item.id}>
          <Typography variant="body2">{foodLabel(item)}</Typography>
          {onUse && (
            <Button
              size="small"
              onClick={() => onUse(item, true)}
              disabled={disabled}
              sx={{ px: 0 }}
            >
              Add {item.name} instead
            </Button>
          )}
        </div>
      ))}
    </Stack>
  );
}
