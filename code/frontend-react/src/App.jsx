import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { useToast } from './components/Toast';
import ProtectedRoute from './components/ProtectedRoute';
import AppShell from './components/AppShell';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import RagPage from './pages/RagPage';
import DocumentsPage from './pages/DocumentsPage';
import ToolsPage from './pages/ToolsPage';
import IntegrationPage from './pages/IntegrationPage';
import UsersPage from './pages/UsersPage';
import DatabasePage from './pages/DatabasePage';
import CachePage from './pages/CachePage';
import HistoryPage from './pages/HistoryPage';
import MemoryPage from './pages/MemoryPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  const { toasts, showToast } = useToast();

  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LoginPage />} />
          <Route element={<ProtectedRoute><AppShell toasts={toasts} /></ProtectedRoute>}>
            <Route path="/dashboard" element={<DashboardPage showToast={showToast} />} />
            <Route path="/rag" element={<RagPage showToast={showToast} />} />
            <Route path="/documents" element={<DocumentsPage showToast={showToast} />} />
            <Route path="/tools" element={<ToolsPage showToast={showToast} />} />
            <Route path="/integration" element={<IntegrationPage showToast={showToast} />} />
            <Route path="/users" element={<UsersPage showToast={showToast} />} />
            <Route path="/database" element={<DatabasePage showToast={showToast} />} />
            <Route path="/cache" element={<CachePage showToast={showToast} />} />
            <Route path="/history" element={<HistoryPage showToast={showToast} />} />
            <Route path="/memory" element={<MemoryPage showToast={showToast} />} />
            <Route path="/settings" element={<SettingsPage showToast={showToast} />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
