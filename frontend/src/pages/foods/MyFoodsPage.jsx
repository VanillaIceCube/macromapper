import { useState } from 'react';
import { Container, Paper } from '@mui/material';
import FoodCatalogPicker from '../../components/meal-editor/FoodCatalogPicker';

export default function MyFoodsPage() {
  const [mode, setMode] = useState('catalog');
  return (
    <Container
      component="main"
      maxWidth="sm"
      sx={{ py: { xs: 2, sm: 4 }, '&:has([data-food-tree])': { maxWidth: 1056 } }}
    >
      <Paper variant="outlined" sx={{ p: { xs: 1.5, sm: 3 } }}>
        <FoodCatalogPicker open mine mode={mode} onModeChange={setMode} />
      </Paper>
    </Container>
  );
}
