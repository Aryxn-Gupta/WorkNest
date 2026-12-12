import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { ToastProvider } from '../src/components/ui/ToastProvider';
import { AuthProvider } from '../src/features/auth/AuthContext';
import { LoginPage } from '../src/features/auth/LoginPage';
import { DashboardPage } from '../src/features/dashboard/DashboardPage';
import { TasksPage } from '../src/features/tasks/TasksPage';
import { worknestApi } from '../src/services/worknestApi';

vi.mock('../src/services/worknestApi', () => ({
  worknestApi: {
    me: vi.fn(),
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    listWorkspaces: vi.fn(),
    getDashboardStats: vi.fn(),
    listTasksPaginated: vi.fn(),
    listUsers: vi.fn(),
    listNotifications: vi.fn(),
    createTask: vi.fn(),
    updateTask: vi.fn(),
    deleteTask: vi.fn(),
  },
}));

function renderWithProviders(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter>{ui}</MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}

describe('WorkNest Frontend', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(worknestApi.me).mockRejectedValue(new Error('Not authenticated'));
    vi.mocked(worknestApi.listWorkspaces).mockResolvedValue([]);
    vi.mocked(worknestApi.listNotifications).mockResolvedValue([]);
  });

  it('validates login form inputs and shows error messages', async () => {
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);

    await user.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/please enter a valid email address/i)).toBeInTheDocument();
    expect(await screen.findByText(/password is required/i)).toBeInTheDocument();
  });

  it('renders real dashboard metrics from backend', async () => {
    vi.mocked(worknestApi.me).mockResolvedValue({
      id: 1,
      name: 'Aryan Gupta',
      email: 'admin@worknest.io',
      role: 'ADMIN',
      manager_id: null,
      manager_name: null,
    });
    vi.mocked(worknestApi.getDashboardStats).mockResolvedValue({
      total_tasks: 12,
      completed_tasks: 5,
      pending_tasks: 3,
      in_progress_tasks: 2,
      in_review_tasks: 2,
      overdue_tasks: 1,
      my_assigned_tasks: 4,
      unread_notifications: 2,
      recent_tasks: [],
      upcoming_deadlines: [],
      recent_activities: [],
    });

    renderWithProviders(<DashboardPage />);

    expect(await screen.findByText('Dashboard Overview')).toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();
    expect(screen.getAllByText('5').length).toBeGreaterThanOrEqual(1);
  });

  it('renders tasks list and switches to kanban board view', async () => {
    const user = userEvent.setup();
    vi.mocked(worknestApi.me).mockResolvedValue({
      id: 1,
      name: 'Admin',
      email: 'admin@worknest.io',
      role: 'ADMIN',
      manager_id: null,
      manager_name: null,
    });
    vi.mocked(worknestApi.listUsers).mockResolvedValue([]);
    vi.mocked(worknestApi.listTasksPaginated).mockResolvedValue({
      items: [
        {
          id: 10,
          title: 'Ship WorkNest Release',
          description: 'Final QA pass',
          status: 'IN_REVIEW',
          priority: 'HIGH',
          labels: 'release',
          due_date: '2026-12-20',
          formatted_due_date: '20-12-2026',
          user_id: 1,
          workspace_id: null,
          created_by_id: 1,
          user_name: 'Admin',
          reporting_manager_name: null,
          created_at: null,
          updated_at: null,
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
      limit: 10,
      offset: 0,
    });

    renderWithProviders(<TasksPage />);

    await waitFor(() => {
      expect(screen.getByText('Ship WorkNest Release')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /board/i }));
    expect(screen.getByText('Ship WorkNest Release')).toBeInTheDocument();
  });
});
