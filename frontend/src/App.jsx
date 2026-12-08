import { BrowserRouter, Route, Routes, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import HistoryPage from './pages/HistoryPage';
import HomePage from './pages/HomePage';
import ReportView from './pages/ReportView';
import ResearchWorkspace from './pages/ResearchWorkspace';
import SavedReportsPage from './pages/SavedReports';
import SettingsPage from './pages/SettingsPage';
import { ToastProvider } from './components/common/Toast';
import { SavedReportsProvider } from './lib/savedReports';

function App() {
  return (
    <ToastProvider>
      <SavedReportsProvider>
        <BrowserRouter>
          <Layout>
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/research/:sessionId" element={<ResearchWorkspace />} />
              <Route path="/reports/:reportId" element={<ReportView />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/saved" element={<SavedReportsPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Layout>
        </BrowserRouter>
      </SavedReportsProvider>
    </ToastProvider>
  );
}

export default App;
