import { useQuery } from '@tanstack/react-query';
import { worknestApi } from '../../services/worknestApi';
import { useAuth } from '../auth/AuthContext';

export function ActivityPage() {
  const { user, activeWorkspaceId } = useAuth();

  const { data: wsActivities = [] } = useQuery({
    queryKey: ['workspace-activities', activeWorkspaceId],
    queryFn: () => worknestApi.listWorkspaceActivities(activeWorkspaceId!),
    enabled: Boolean(activeWorkspaceId),
  });

  const { data: apiLogs = [] } = useQuery({
    queryKey: ['api-logs'],
    queryFn: () => worknestApi.listApiLogs(50),
    enabled: user?.role === 'ADMIN',
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Activity &amp; Audit History</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Immutable workspace activity trail and system HTTP audit logs.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-semibold text-slate-900 dark:text-white">
          Workspace Activity Trail
        </h2>
        {!activeWorkspaceId ? (
          <p className="mt-3 text-sm text-slate-500">
            Select an active workspace in the sidebar to view its workspace-wide activity log.
          </p>
        ) : wsActivities.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No activity recorded in this workspace yet.</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {wsActivities.map((a) => (
              <li key={a.id} className="border-b border-slate-100 pb-2 text-sm dark:border-slate-800">
                <strong className="text-indigo-600 dark:text-indigo-400">{a.action}</strong> by{' '}
                {a.actor_name || 'System'} — {a.details}{' '}
                <span className="text-xs text-slate-400">({new Date(a.created_at).toLocaleString()})</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      {user?.role === 'ADMIN' && (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="border-b border-slate-200 p-4 dark:border-slate-800">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              API Request Audit Logs (Admin Only)
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 uppercase text-slate-500 dark:bg-slate-800/50">
                <tr>
                  <th className="px-4 py-2.5">Method</th>
                  <th className="px-4 py-2.5">Path</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Duration</th>
                  <th className="px-4 py-2.5">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {apiLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="px-4 py-2 font-semibold">{log.method}</td>
                    <td className="px-4 py-2 font-mono">{log.path}</td>
                    <td className="px-4 py-2">{log.status_code}</td>
                    <td className="px-4 py-2">{log.duration_ms.toFixed(1)} ms</td>
                    <td className="px-4 py-2 text-slate-500">{new Date(log.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
