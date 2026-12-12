import { useAuth } from '../auth/AuthContext';

export function SettingsPage() {
  const { user, theme, toggleTheme } = useAuth();

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Profile &amp; Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Your WorkNest account details and appearance preferences.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-semibold text-slate-900 dark:text-white">User Profile</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 text-sm">
          <div>
            <span className="text-slate-500">Full Name</span>
            <p className="font-medium text-slate-900 dark:text-white">{user?.name}</p>
          </div>
          <div>
            <span className="text-slate-500">Email</span>
            <p className="font-medium text-slate-900 dark:text-white">{user?.email}</p>
          </div>
          <div>
            <span className="text-slate-500">Organization Role</span>
            <p className="font-medium text-slate-900 dark:text-white">{user?.role}</p>
          </div>
          <div>
            <span className="text-slate-500">Reporting Manager</span>
            <p className="font-medium text-slate-900 dark:text-white">{user?.manager_name || 'None'}</p>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <div>
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Appearance</h2>
          <p className="text-sm text-slate-500">Current theme: {theme}</p>
        </div>
        <button
          type="button"
          onClick={toggleTheme}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Switch to {theme === 'dark' ? 'Light' : 'Dark'} Mode
        </button>
      </div>
    </div>
  );
}
