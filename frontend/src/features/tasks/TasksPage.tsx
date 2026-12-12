import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Kanban, List, Plus, Search, Trash2, Edit2, Eye } from 'lucide-react';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { PriorityBadge, StatusBadge } from '../../components/ui/StatusBadge';
import { useToast } from '../../components/ui/ToastProvider';
import { worknestApi } from '../../services/worknestApi';
import type { Task, TaskPriority, TaskStatus } from '../../types/api';
import { useAuth } from '../auth/AuthContext';
import { TaskDetailModal } from './TaskDetailModal';
import { TaskFormModal, type TaskFormValues } from './TaskFormModal';

const WORKFLOW_COLUMNS: TaskStatus[] = ['TODO', 'IN_PROGRESS', 'IN_REVIEW', 'COMPLETED'];

export function TasksPage({ myTasksOnly = false }: { myTasksOnly?: boolean }) {
  const { user, activeWorkspaceId } = useAuth();
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const [viewMode, setViewMode] = useState<'list' | 'board'>('list');
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<TaskStatus | ''>('');
  const [priorityFilter, setPriorityFilter] = useState<TaskPriority | ''>('');
  const [sortBy, setSortBy] = useState('id');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  const [formOpen, setFormOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  const [detailTask, setDetailTask] = useState<Task | null>(null);
  const [deletingTask, setDeletingTask] = useState<Task | null>(null);

  const canManageTasks = user?.role !== 'EMPLOYEE' || activeWorkspaceId !== null;

  const { data: paginatedData, isLoading } = useQuery({
    queryKey: [
      'tasks',
      myTasksOnly ? user?.id : 'all',
      activeWorkspaceId,
      page,
      search,
      statusFilter,
      priorityFilter,
      sortBy,
      sortOrder,
    ],
    queryFn: () =>
      worknestApi.listTasksPaginated({
        page,
        limit: 10,
        workspace_id: activeWorkspaceId,
        search,
        status: statusFilter,
        priority: priorityFilter,
        assignee_id: myTasksOnly ? user?.id : null,
        sort_by: sortBy,
        sort_order: sortOrder,
      }),
    enabled: Boolean(user),
  });

  const { data: users = [] } = useQuery({
    queryKey: ['users-dropdown'],
    queryFn: worknestApi.listUsers,
    enabled: Boolean(user && user.role !== 'EMPLOYEE'),
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: TaskStatus }) =>
      worknestApi.updateTask(id, { status }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['tasks'] });
      void queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] });
      showToast('Task status updated');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Invalid transition', 'error'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => worknestApi.deleteTask(id),
    onSuccess: () => {
      setDeletingTask(null);
      void queryClient.invalidateQueries({ queryKey: ['tasks'] });
      void queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] });
      showToast('Task deleted');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Delete failed', 'error'),
  });

  const handleSaveTask = async (values: TaskFormValues) => {
    const payload = {
      title: values.title,
      description: values.description || null,
      status: values.status,
      priority: values.priority,
      labels: values.labels || null,
      due_date: values.due_date || null,
      user_id: values.user_id ? Number(values.user_id) : null,
      workspace_id: activeWorkspaceId,
    };

    try {
      if (editingTask) {
        await worknestApi.updateTask(editingTask.id, payload);
        showToast('Task updated');
      } else {
        await worknestApi.createTask(payload);
        showToast('Task created');
      }
      setFormOpen(false);
      setEditingTask(null);
      void queryClient.invalidateQueries({ queryKey: ['tasks'] });
      void queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Could not save task', 'error');
    }
  };

  const tasks = paginatedData?.items ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            {myTasksOnly ? 'My Assigned Tasks' : 'All Tasks'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Workflow: TODO → IN_PROGRESS → IN_REVIEW → COMPLETED
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 dark:border-slate-800 dark:bg-slate-900">
            <button
              type="button"
              onClick={() => setViewMode('list')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
                viewMode === 'list' ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              <List className="h-3.5 w-3.5" /> List
            </button>
            <button
              type="button"
              onClick={() => setViewMode('board')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
                viewMode === 'board' ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              <Kanban className="h-3.5 w-3.5" /> Board
            </button>
          </div>

          {canManageTasks && (
            <button
              type="button"
              onClick={() => {
                setEditingTask(null);
                setFormOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              <Plus className="h-4 w-4" /> New Task
            </button>
          )}
        </div>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search tasks by title or description..."
            className="w-full rounded-lg border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-sm outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as TaskStatus | '');
            setPage(1);
          }}
          aria-label="Filter by status"
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="">All Statuses</option>
          {WORKFLOW_COLUMNS.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>

        <select
          value={priorityFilter}
          onChange={(e) => {
            setPriorityFilter(e.target.value as TaskPriority | '');
            setPage(1);
          }}
          aria-label="Filter by priority"
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="">All Priorities</option>
          {(['LOW', 'MEDIUM', 'HIGH', 'URGENT'] as TaskPriority[]).map((p) => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>

        <select
          value={`${sortBy}:${sortOrder}`}
          onChange={(e) => {
            const [field, ord] = e.target.value.split(':');
            setSortBy(field);
            setSortOrder(ord as 'asc' | 'desc');
          }}
          aria-label="Sort tasks"
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="id:desc">Newest First</option>
          <option value="due_date:asc">Due Date (Earliest)</option>
          <option value="priority:desc">Priority</option>
          <option value="title:asc">Title (A-Z)</option>
        </select>
      </div>

      {isLoading ? (
        <div className="h-64 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
      ) : tasks.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center dark:border-slate-700 dark:bg-slate-900">
          <p className="text-sm font-medium text-slate-700 dark:text-slate-300">No tasks match your filters.</p>
        </div>
      ) : viewMode === 'list' ? (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/50">
                <tr>
                  <th className="px-4 py-3">Task</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Assignee</th>
                  <th className="px-4 py-3">Due Date</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {tasks.map((task) => (
                  <tr key={task.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900 dark:text-white">{task.title}</div>
                      {task.labels && <div className="text-xs text-slate-500">{task.labels}</div>}
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={task.status}
                        aria-label={`Status for ${task.title}`}
                        onChange={(e) =>
                          statusMutation.mutate({ id: task.id, status: e.target.value as TaskStatus })
                        }
                        className="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs font-medium dark:border-slate-700 dark:bg-slate-950"
                      >
                        {WORKFLOW_COLUMNS.map((s) => (
                          <option key={s} value={s}>{s}</option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3"><PriorityBadge priority={task.priority} /></td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-300">{task.user_name || 'Unassigned'}</td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-300">{task.formatted_due_date || '—'}</td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => setDetailTask(task)}
                          className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-indigo-600 dark:hover:bg-slate-800"
                          title="Details, Comments & Attachments"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        {user?.role !== 'EMPLOYEE' && (
                          <>
                            <button
                              type="button"
                              onClick={() => {
                                setEditingTask(task);
                                setFormOpen(true);
                              }}
                              className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-indigo-600 dark:hover:bg-slate-800"
                              title="Edit"
                            >
                              <Edit2 className="h-4 w-4" />
                            </button>
                            <button
                              type="button"
                              onClick={() => setDeletingTask(task)}
                              className="rounded p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950"
                              title="Delete"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {paginatedData && paginatedData.total_pages > 1 && (
            <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-500 dark:border-slate-800">
              <span>
                Page {paginatedData.page} of {paginatedData.total_pages} ({paginatedData.total} total)
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="rounded border border-slate-200 px-3 py-1 disabled:opacity-40 dark:border-slate-700"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= paginatedData.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded border border-slate-200 px-3 py-1 disabled:opacity-40 dark:border-slate-700"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
          {WORKFLOW_COLUMNS.map((col) => {
            const colTasks = tasks.filter((t) => t.status === col);
            return (
              <div key={col} className="rounded-xl border border-slate-200 bg-slate-100/70 p-3 dark:border-slate-800 dark:bg-slate-900/60">
                <div className="mb-3 flex items-center justify-between">
                  <StatusBadge status={col} />
                  <span className="text-xs font-semibold text-slate-500">{colTasks.length}</span>
                </div>
                <div className="space-y-2.5">
                  {colTasks.map((t) => (
                    <div
                      key={t.id}
                      onClick={() => setDetailTask(t)}
                      className="cursor-pointer rounded-lg border border-slate-200 bg-white p-3 shadow-xs hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-900"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <PriorityBadge priority={t.priority} />
                        <span className="text-[11px] text-slate-400">#{t.id}</span>
                      </div>
                      <p className="mt-2 text-sm font-medium text-slate-900 dark:text-white">{t.title}</p>
                      <p className="mt-1 text-xs text-slate-500">{t.user_name || 'Unassigned'}</p>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <TaskFormModal
        open={formOpen}
        editingTask={editingTask}
        assignees={users}
        onClose={() => {
          setFormOpen(false);
          setEditingTask(null);
        }}
        onSubmit={handleSaveTask}
      />

      <TaskDetailModal task={detailTask} onClose={() => setDetailTask(null)} />

      <ConfirmDialog
        open={Boolean(deletingTask)}
        title="Delete Task"
        message={`Are you sure you want to delete "${deletingTask?.title}"? Immutable audit history will be preserved.`}
        confirmLabel="Delete Task"
        isLoading={deleteMutation.isPending}
        onCancel={() => setDeletingTask(null)}
        onConfirm={() => deletingTask && deleteMutation.mutate(deletingTask.id)}
      />
    </div>
  );
}
