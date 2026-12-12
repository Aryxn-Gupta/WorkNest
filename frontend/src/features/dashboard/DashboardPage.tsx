import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Eye,
  FolderKanban,
  ListChecks,
  UserCheck,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { PriorityBadge, StatusBadge } from '../../components/ui/StatusBadge';
import { worknestApi } from '../../services/worknestApi';
import { useAuth } from '../auth/AuthContext';

export function DashboardPage() {
  const { activeWorkspaceId, workspaces } = useAuth();
  const activeWs = workspaces.find((w) => w.id === activeWorkspaceId);

  const { data: stats, isLoading, isError, error } = useQuery({
    queryKey: ['dashboard-stats', activeWorkspaceId],
    queryFn: () => worknestApi.getDashboardStats(activeWorkspaceId),
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-28 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
          ))}
        </div>
        <div className="h-64 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
      </div>
    );
  }

  if (isError || !stats) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
        Failed to load dashboard metrics: {error instanceof Error ? error.message : 'Unknown error'}
      </div>
    );
  }

  const cards = [
    { label: 'Total Tasks', value: stats.total_tasks, icon: ListChecks, tone: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-950 dark:text-indigo-400' },
    { label: 'Completed', value: stats.completed_tasks, icon: CheckCircle2, tone: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950 dark:text-emerald-400' },
    { label: 'In Progress', value: stats.in_progress_tasks, icon: Clock, tone: 'text-blue-600 bg-blue-50 dark:bg-blue-950 dark:text-blue-400' },
    { label: 'In Review', value: stats.in_review_tasks, icon: Eye, tone: 'text-amber-600 bg-amber-50 dark:bg-amber-950 dark:text-amber-400' },
    { label: 'Pending (To Do)', value: stats.pending_tasks, icon: FolderKanban, tone: 'text-slate-600 bg-slate-100 dark:bg-slate-800 dark:text-slate-300' },
    { label: 'Overdue Tasks', value: stats.overdue_tasks, icon: AlertTriangle, tone: 'text-red-600 bg-red-50 dark:bg-red-950 dark:text-red-400' },
    { label: 'Assigned to Me', value: stats.my_assigned_tasks, icon: UserCheck, tone: 'text-violet-600 bg-violet-50 dark:bg-violet-950 dark:text-violet-400' },
  ];

  const totalForBar = Math.max(stats.total_tasks, 1);
  const distribution = [
    { label: 'To Do', count: stats.pending_tasks, color: 'bg-slate-400' },
    { label: 'In Progress', count: stats.in_progress_tasks, color: 'bg-blue-500' },
    { label: 'In Review', count: stats.in_review_tasks, color: 'bg-amber-500' },
    { label: 'Completed', count: stats.completed_tasks, color: 'bg-emerald-500' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {activeWs ? `${activeWs.name} Overview` : 'Dashboard Overview'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time metrics across your accessible tasks and workspaces.
          </p>
        </div>
        <Link
          to="/tasks"
          className="inline-flex items-center justify-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Manage Tasks
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-slate-500 dark:text-slate-400">{card.label}</span>
                <span className={`rounded-lg p-2 ${card.tone}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <p className="mt-3 text-3xl font-bold text-slate-900 dark:text-white">{card.value}</p>
            </div>
          );
        })}
      </div>

      {/* Status distribution bar derived from actual backend counts */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Workflow Distribution</h2>
        <div className="mt-3 flex h-3 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
          {distribution.map((seg) => (
            <div
              key={seg.label}
              className={seg.color}
              style={{ width: `${(seg.count / totalForBar) * 100}%` }}
              title={`${seg.label}: ${seg.count}`}
            />
          ))}
        </div>
        <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-600 dark:text-slate-400">
          {distribution.map((seg) => (
            <div key={seg.label} className="flex items-center gap-1.5">
              <span className={`h-2.5 w-2.5 rounded-full ${seg.color}`} />
              <span>{seg.label}: <strong className="text-slate-900 dark:text-white">{seg.count}</strong></span>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Recent Tasks */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Recent Tasks</h2>
          {stats.recent_tasks.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">No tasks found in this scope.</p>
          ) : (
            <ul className="mt-4 divide-y divide-slate-100 dark:divide-slate-800">
              {stats.recent_tasks.map((task) => (
                <li key={task.id} className="flex items-center justify-between py-3 gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900 dark:text-white">{task.title}</p>
                    <p className="text-xs text-slate-500">{task.user_name || 'Unassigned'}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <PriorityBadge priority={task.priority} />
                    <StatusBadge status={task.status} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Upcoming Deadlines */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Upcoming Deadlines (Next 7 Days)</h2>
          {stats.upcoming_deadlines.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">No upcoming deadlines in the next 7 days.</p>
          ) : (
            <ul className="mt-4 divide-y divide-slate-100 dark:divide-slate-800">
              {stats.upcoming_deadlines.map((task) => (
                <li key={task.id} className="flex items-center justify-between py-3 gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900 dark:text-white">{task.title}</p>
                    <p className="text-xs text-slate-500">Due: {task.formatted_due_date || task.due_date}</p>
                  </div>
                  <StatusBadge status={task.status} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Recent Activity */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-semibold text-slate-900 dark:text-white">Recent Activity</h2>
        {stats.recent_activities.length === 0 ? (
          <p className="mt-4 text-sm text-slate-500">No activity recorded yet.</p>
        ) : (
          <ul className="mt-4 space-y-2.5">
            {stats.recent_activities.map((act) => (
              <li key={act.id} className="flex flex-wrap items-center justify-between gap-2 text-sm border-b border-slate-100 pb-2 dark:border-slate-800">
                <div>
                  <span className="font-semibold text-indigo-600 dark:text-indigo-400">{act.action}</span>{' '}
                  <span className="text-slate-700 dark:text-slate-300">by {act.actor_name || 'System'}</span>
                  {act.details && <span className="text-slate-500"> — {act.details}</span>}
                </div>
                <span className="text-xs text-slate-400">{new Date(act.created_at).toLocaleString()}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
