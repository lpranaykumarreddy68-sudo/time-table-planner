import { useCallback, useState } from 'react';
import Sidebar from './components/Sidebar';
import ToastContainer from './components/Toast';
import DashboardPage from './pages/DashboardPage';
import SetupDataPage from './pages/SetupDataPage';
import GeneratePage from './pages/GeneratePage';
import ViewSchedulesPage from './pages/ViewSchedulesPage';
import SubstitutionsPage from './pages/SubstitutionsPage';

export default function App() {
  const [activePage, setActivePage] = useState('dashboard');
  const [collapsed, setCollapsed] = useState(false);
  const [toasts, setToasts] = useState([]);

  const addToast = useCallback((type, title, message) => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, type, title, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5000);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
      />

      <main
        className={`print-full-width transition-all duration-200 ${
          collapsed ? 'ml-[72px]' : 'ml-64'
        }`}
      >
        <div className="mx-auto max-w-7xl px-6 py-8">
          {activePage === 'dashboard' && (
            <DashboardPage onNavigate={setActivePage} addToast={addToast} />
          )}
          {activePage === 'setup' && <SetupDataPage addToast={addToast} />}
          {activePage === 'generate' && (
            <GeneratePage onNavigate={setActivePage} addToast={addToast} />
          )}
          {activePage === 'schedules' && (
            <ViewSchedulesPage onNavigate={setActivePage} addToast={addToast} />
          )}
          {activePage === 'substitutions' && <SubstitutionsPage addToast={addToast} />}
        </div>
      </main>

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
