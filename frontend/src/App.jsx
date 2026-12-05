import { BrowserRouter, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import HistoryPage from './pages/HistoryPage';
import HomePage from './pages/HomePage';
import ReportView from './pages/ReportView';
import ResearchWorkspace from './pages/ResearchWorkspace';

function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/research/:sessionId" element={<ResearchWorkspace />} />
          <Route path="/reports/:reportId" element={<ReportView />} />
          <Route path="/history" element={<HistoryPage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;
