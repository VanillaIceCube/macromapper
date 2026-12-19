import { Box, Link } from '@mui/material';
import { formatConfidenceScore } from '../../utils/nutritionFormatting';

export default function NutritionSourceDetails({
  label,
  provenanceLabel,
  producer,
  estimationProvider,
  confidence,
  sources = [],
}) {
  return (
    <Box
      component="dl"
      aria-label={label}
      sx={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'baseline',
        gap: '4px 16px',
        m: 0,
        mt: 1,
        paddingBlockStart: '6px',
        borderBlockStart: '1px solid var(--atlas-border)',
        fontSize: '0.75rem',
        lineHeight: 1.5,
        '& > div': { display: 'flex', flexWrap: 'wrap', gap: '0 4px', minWidth: 0 },
        '& dt': { color: 'var(--muted-text)' },
        '& dd': { minWidth: 0, m: 0, fontWeight: 600, overflowWrap: 'anywhere' },
        '& ul': { m: 0, p: 0, listStyle: 'none' },
      }}
    >
      <div>
        <dt>Provenance</dt>
        <dd>{provenanceLabel}</dd>
      </div>
      {producer && (
        <div>
          <dt>Producer</dt>
          <dd>{producer}</dd>
        </div>
      )}
      {estimationProvider && (
        <div>
          <dt>Estimation provider</dt>
          <dd>{estimationProvider}</dd>
        </div>
      )}
      <div>
        <dt>Confidence</dt>
        <dd>{formatConfidenceScore(confidence) ?? 'Not scored'}</dd>
      </div>
      {sources.length > 0 && (
        <Box sx={{ flexBasis: '100%' }}>
          <dt>{sources.length === 1 ? 'Source' : 'Sources'}</dt>
          <dd>
            <ul>
              {sources.map((source) => (
                <li key={source.url}>
                  <Link href={source.url} target="_blank" rel="noopener noreferrer">
                    {source.title || source.url}
                  </Link>
                  {source.is_official && ' · Official Source'}
                </li>
              ))}
            </ul>
          </dd>
        </Box>
      )}
    </Box>
  );
}
