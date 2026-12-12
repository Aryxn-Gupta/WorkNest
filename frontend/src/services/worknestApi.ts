import { apiRequest } from './apiClient';
import type {
  ApiLogItem,
  AuthTokenResponse,
  DashboardStats,
  NotificationItem,
  PaginatedResponse,
  Task,
  TaskActivity,
  TaskAttachment,
  TaskComment,
  TaskPriority,
  TaskStatus,
  User,
  UserRole,
  Workspace,
  WorkspaceMember,
  WorkspaceRole,
} from '../types/api';

export interface TaskQueryParams {
  page?: number;
  limit?: number;
  all?: boolean;
  workspace_id?: number | null;
  search?: string;
  status?: TaskStatus | '';
  priority?: TaskPriority | '';
  assignee_id?: number | null;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
}

export const worknestApi = {
  // Auth
  login: (payload: { email: string; password: string }) =>
    apiRequest<AuthTokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  register: (payload: { name: string; email: string; password: string }) =>
    apiRequest<AuthTokenResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  me: () => apiRequest<User>('/auth/me'),

  logout: () => apiRequest<{ message: string }>('/auth/logout', { method: 'POST' }),

  // Dashboard
  getDashboardStats: (workspaceId?: number | null) => {
    const query = workspaceId ? `?workspace_id=${workspaceId}` : '';
    return apiRequest<DashboardStats>(`/dashboard/stats${query}`);
  },

  // Workspaces
  listWorkspaces: () => apiRequest<Workspace[]>('/workspaces'),

  createWorkspace: (payload: { name: string; description?: string | null }) =>
    apiRequest<Workspace>('/workspaces', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateWorkspace: (id: number, payload: { name?: string; description?: string | null }) =>
    apiRequest<Workspace>(`/workspaces/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteWorkspace: (id: number) =>
    apiRequest<void>(`/workspaces/${id}`, { method: 'DELETE' }),

  listWorkspaceMembers: (workspaceId: number) =>
    apiRequest<WorkspaceMember[]>(`/workspaces/${workspaceId}/members`),

  addWorkspaceMember: (workspaceId: number, payload: { email: string; role: WorkspaceRole }) =>
    apiRequest<WorkspaceMember>(`/workspaces/${workspaceId}/members`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateWorkspaceMemberRole: (workspaceId: number, userId: number, role: WorkspaceRole) =>
    apiRequest<WorkspaceMember>(`/workspaces/${workspaceId}/members/${userId}`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    }),

  removeWorkspaceMember: (workspaceId: number, userId: number) =>
    apiRequest<void>(`/workspaces/${workspaceId}/members/${userId}`, {
      method: 'DELETE',
    }),

  listWorkspaceActivities: (workspaceId: number) =>
    apiRequest<TaskActivity[]>(`/workspaces/${workspaceId}/activities`),

  // Tasks
  listTasksPaginated: (params: TaskQueryParams = {}) => {
    const qs = new URLSearchParams();
    qs.set('page', String(params.page ?? 1));
    qs.set('limit', String(params.limit ?? 10));
    if (params.workspace_id) qs.set('workspace_id', String(params.workspace_id));
    if (params.search) qs.set('search', params.search);
    if (params.status) qs.set('status', params.status);
    if (params.priority) qs.set('priority', params.priority);
    if (params.assignee_id) qs.set('assignee_id', String(params.assignee_id));
    if (params.sort_by) qs.set('sort_by', params.sort_by);
    if (params.sort_order) qs.set('sort_order', params.sort_order);
    return apiRequest<PaginatedResponse<Task>>(`/tasks?${qs.toString()}`);
  },

  listAllTasks: (params: TaskQueryParams = {}) => {
    const qs = new URLSearchParams();
    qs.set('all', 'true');
    if (params.workspace_id) qs.set('workspace_id', String(params.workspace_id));
    if (params.search) qs.set('search', params.search);
    if (params.status) qs.set('status', params.status);
    if (params.priority) qs.set('priority', params.priority);
    if (params.assignee_id) qs.set('assignee_id', String(params.assignee_id));
    if (params.sort_by) qs.set('sort_by', params.sort_by);
    if (params.sort_order) qs.set('sort_order', params.sort_order);
    return apiRequest<Task[]>(`/tasks?${qs.toString()}`);
  },

  createTask: (payload: {
    title: string;
    description?: string | null;
    status?: TaskStatus;
    priority?: TaskPriority;
    labels?: string | null;
    due_date?: string | null;
    user_id?: number | null;
    workspace_id?: number | null;
  }) =>
    apiRequest<Task>('/tasks', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateTask: (
    taskId: number,
    payload: Partial<{
      title: string;
      description: string | null;
      status: TaskStatus;
      priority: TaskPriority;
      labels: string | null;
      due_date: string | null;
      user_id: number | null;
    }>
  ) =>
    apiRequest<Task>(`/tasks/${taskId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteTask: (taskId: number) =>
    apiRequest<void>(`/tasks/${taskId}`, { method: 'DELETE' }),

  // Comments, Attachments, Activities
  listTaskComments: (taskId: number) =>
    apiRequest<TaskComment[]>(`/tasks/${taskId}/comments`),

  addTaskComment: (taskId: number, content: string) =>
    apiRequest<TaskComment>(`/tasks/${taskId}/comments`, {
      method: 'POST',
      body: JSON.stringify({ content }),
    }),

  listTaskActivities: (taskId: number) =>
    apiRequest<TaskActivity[]>(`/tasks/${taskId}/activities`),

  listTaskAttachments: (taskId: number) =>
    apiRequest<TaskAttachment[]>(`/tasks/${taskId}/attachments`),

  uploadTaskAttachment: (taskId: number, file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiRequest<TaskAttachment>(`/tasks/${taskId}/attachments`, {
      method: 'POST',
      body: formData,
    });
  },

  downloadAttachmentBlob: async (taskId: number, attachmentId: number): Promise<Blob> => {
    const res = await fetch(`/api/v1/tasks/${taskId}/attachments/${attachmentId}/download`, {
      credentials: 'include',
    });
    if (!res.ok) {
      throw new Error('Failed to download attachment');
    }
    return res.blob();
  },

  // Users & Team
  listUsers: () => apiRequest<User[]>('/users?all=true'),

  createUser: (payload: {
    name: string;
    email: string;
    password: string;
    role: UserRole;
    manager_id?: number | null;
  }) =>
    apiRequest<User>('/users', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateUser: (
    userId: number,
    payload: Partial<{ name: string; email: string; role: UserRole; manager_id: number | null }>
  ) =>
    apiRequest<User>(`/users/${userId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteUser: (userId: number) =>
    apiRequest<void>(`/users/${userId}`, { method: 'DELETE' }),

  // Notifications & Logs
  listNotifications: () => apiRequest<NotificationItem[]>('/notifications'),

  markNotificationRead: (id: number) =>
    apiRequest<NotificationItem>(`/notifications/${id}/read`, { method: 'PATCH' }),

  markAllNotificationsRead: () =>
    apiRequest<{ marked_read: number }>('/notifications/read-all', { method: 'POST' }),

  listApiLogs: (limit = 50) => apiRequest<ApiLogItem[]>(`/logs?limit=${limit}`),
};
