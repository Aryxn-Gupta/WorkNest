export type UserRole = 'ADMIN' | 'MANAGER' | 'EMPLOYEE';
export type WorkspaceRole = 'OWNER' | 'ADMIN' | 'MANAGER' | 'MEMBER';
export type TaskStatus = 'TODO' | 'IN_PROGRESS' | 'IN_REVIEW' | 'COMPLETED';
export type TaskPriority = 'LOW' | 'MEDIUM' | 'HIGH' | 'URGENT';

export interface User {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  manager_id: number | null;
  manager_name: string | null;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Workspace {
  id: number;
  name: string;
  slug: string;
  description: string | null;
  owner_id: number;
  created_at: string;
  current_user_role: WorkspaceRole | null;
}

export interface WorkspaceMember {
  id: number;
  workspace_id: number;
  user_id: number;
  role: WorkspaceRole;
  joined_at: string;
  user_name: string | null;
  user_email: string | null;
}

export interface Task {
  id: number;
  title: string;
  description: string | null;
  status: TaskStatus;
  priority: TaskPriority;
  labels: string | null;
  due_date: string | null;
  formatted_due_date: string | null;
  user_id: number | null;
  workspace_id: number | null;
  created_by_id: number | null;
  user_name: string | null;
  reporting_manager_name: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  limit: number;
  offset: number;
}

export interface TaskComment {
  id: number;
  task_id: number;
  author_id: number | null;
  author_name: string | null;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface TaskActivity {
  id: number;
  task_id: number | null;
  task_id_snapshot: number;
  workspace_id: number | null;
  actor_id: number | null;
  actor_name: string | null;
  action: string;
  details: string | null;
  created_at: string;
}

export interface TaskAttachment {
  id: number;
  task_id: number;
  uploaded_by_id: number | null;
  uploaded_by_name: string | null;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  user_id: number;
  workspace_id: number | null;
  task_id: number | null;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface ApiLogItem {
  id: number;
  method: string;
  path: string;
  status_code: number;
  duration_ms: number;
  client_ip: string | null;
  created_at: string;
}

export interface DashboardStats {
  total_tasks: number;
  completed_tasks: number;
  pending_tasks: number;
  in_progress_tasks: number;
  in_review_tasks: number;
  overdue_tasks: number;
  my_assigned_tasks: number;
  unread_notifications: number;
  recent_tasks: Task[];
  upcoming_deadlines: Task[];
  recent_activities: TaskActivity[];
}
