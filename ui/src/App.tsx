import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { InvestigationList } from './components/InvestigationList';
import { InvestigationDetail } from './components/InvestigationDetail';
import { CreateInvestigation } from './components/CreateInvestigation';
import { Layout } from './components/Layout';

// Create React Query client
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<Navigate to="/investigations" replace />} />
            <Route path="/investigations" element={<InvestigationList />} />
            <Route path="/investigations/new" element={<CreateInvestigation />} />
            <Route path="/investigations/:id" element={<InvestigationDetail />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
