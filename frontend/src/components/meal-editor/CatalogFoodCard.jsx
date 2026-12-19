import AddIcon from '@mui/icons-material/Add';
import CheckIcon from '@mui/icons-material/Check';
import {
  Box,
  ButtonBase,
  Chip,
  Collapse,
  IconButton,
  Link,
  Stack,
  Typography,
} from '@mui/material';
import { savedNutrientValues } from '../../domain/nutrition';
import { formatConfidenceScore, formatNutritionAmount } from '../../utils/nutritionFormatting';
import { NutritionCards } from '../nutrition/NutritionCards';
import { foodEvidenceLabel } from '../nutrition/nutritionPresentation';

export default function CatalogFoodCard({
  food,
  disabled,
  selected,
  detailsOpen,
  onToggleFood,
  onToggleDetails,
}) {
  const version = food.current_version || {};
  const source = foodEvidenceLabel(version);
  const serving =
    version.serving_label ||
    `${formatNutritionAmount(version.serving_quantity)} ${version.serving_unit || 'serving'}`;
  const nutrients = savedNutrientValues(version.nutrients);
  const confidence = formatConfidenceScore(version.confidence_score);
  const visibility =
    food.visibility === 'private' ? 'Private' : food.visibility === 'public' ? 'Public' : 'Catalog';
  const detailsId = `catalog-food-details-${food.id}`;
  return (
    <Box
      component="li"
      sx={{ listStyle: 'none', py: 0.75, '& + li': { borderTop: '1px solid var(--atlas-border)' } }}
    >
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
        <Typography component="h4" aria-label={food.name} sx={{ minWidth: 0, flex: 1, m: 0 }}>
          <ButtonBase
            aria-label={`${detailsOpen ? 'Hide' : 'Show'} catalog details for ${food.name}`}
            aria-controls={detailsId}
            aria-expanded={detailsOpen}
            onClick={() => onToggleDetails(food.id)}
            sx={{
              width: '100%',
              minHeight: 44,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'flex-start',
              textAlign: 'left',
              borderRadius: 'var(--atlas-radius-compact)',
              '&.Mui-focusVisible': { outline: '2px solid var(--atlas-forest)' },
            }}
          >
            <Typography
              component="span"
              variant="body2"
              sx={{ fontWeight: 750, overflowWrap: 'anywhere' }}
            >
              {food.name}
            </Typography>
            <Typography
              component="span"
              variant="caption"
              color="text.secondary"
              sx={{ overflowWrap: 'anywhere' }}
            >
              <span>{serving}</span>
              {' · '}
              <span className="numeric-data">{formatNutritionAmount(nutrients.calories)} kcal</span>
              {food.producer && (
                <>
                  {' '}
                  · <span>{food.producer}</span>
                </>
              )}
            </Typography>
          </ButtonBase>
        </Typography>
        {onToggleFood ? (
          <IconButton
            size="small"
            disabled={disabled}
            aria-pressed={Boolean(selected)}
            aria-label={selected ? `Remove ${food.name} from meal` : `Add ${food.name} to meal`}
            onClick={() => onToggleFood(food)}
            sx={{
              borderRadius: 'var(--atlas-radius-surface)',
              border: '1px solid',
              borderColor: selected ? 'transparent' : 'var(--atlas-border-strong)',
              color: 'var(--atlas-forest-dark)',
              bgcolor: selected ? 'var(--atlas-forest-soft)' : 'var(--surface-background)',
            }}
          >
            {selected ? <CheckIcon fontSize="small" /> : <AddIcon fontSize="small" />}
          </IconButton>
        ) : (
          <Chip size="small" label={visibility} variant="outlined" />
        )}
      </Stack>
      <Box id={detailsId}>
        <Collapse in={detailsOpen} unmountOnExit>
          <Stack
            component="section"
            aria-label={`${food.name} catalog details`}
            spacing={1}
            sx={{
              p: 1.25,
              my: 0.5,
              bgcolor: 'var(--page-background)',
              borderRadius: 'var(--atlas-radius-compact)',
            }}
          >
            <NutritionCards values={nutrients} ariaLabel={`${food.name} catalog nutrition`} />
            <Stack direction="row" spacing={0.75} useFlexGap sx={{ flexWrap: 'wrap' }}>
              {food.producer && <Chip size="small" label={food.producer} variant="outlined" />}
              <Chip size="small" label={visibility} variant="outlined" />
              <Chip size="small" label={source} variant="outlined" />
              {confidence && (
                <Chip size="small" label={`${confidence} Confidence`} variant="outlined" />
              )}
            </Stack>
            {version.sources?.length ? (
              <Stack component="ul" spacing={0.25} sx={{ m: 0, pl: 2 }}>
                {version.sources.map((entry) => (
                  <Typography component="li" variant="caption" key={entry.url || entry.title}>
                    {entry.url ? (
                      <Link href={entry.url} target="_blank" rel="noopener noreferrer">
                        {entry.title || entry.url}
                      </Link>
                    ) : (
                      entry.title
                    )}
                  </Typography>
                ))}
              </Stack>
            ) : (
              <Typography variant="caption" color="text.secondary">
                No source links were provided for this estimate.
              </Typography>
            )}
          </Stack>
        </Collapse>
      </Box>
    </Box>
  );
}
