import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Trash2, UserPlus } from 'lucide-react';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { useToast } from '../../components/ui/ToastProvider';
import { worknestApi } from '../../services/worknestApi';
import type { User, UserRole } from '../../types/api';
import { useAuth } from '../auth/AuthContext';

export function TeamPage() {
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<UserRole>('EMPLOYEE');
  const [managerId, setManagerId] = useState('');
  const [deletingUser, setDeletingUser] = useState<User | null>(null);

  const { data: users = [], isLoading } = useQuery({
    queryKey: ['users'],
    queryFn: worknestApi.listUsers,
  });

  const managers = users.filter((u) => u.role === 'MANAGER' || u.role === 'ADMIN');

  const createMutation = useMutation({
    mutationFn: () =>
      worknestApi.createUser({
        name: name.trim(),
        email: email.trim(),
        password,
        role,
        manager_id: managerId ? Number(managerId) : null,
      }),
    onSuccess: () => {
      setName('');
      setEmail('');
      setPassword('');
      setManagerId('');
      void queryClient.invalidateQueries({ queryKey: ['users'] });
      showToast('Team member created');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Failed to create user', 'error'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => worknestApi.deleteUser(id),
    onSuccess: () => {
      setDeletingUser(null);
      void queryClient.invalidateQueries({ queryKey: ['users'] });
      showToast('User removed');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Delete failed', 'error'),
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Team &amp; Organization</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage ADMIN, MANAGER, and EMPLOYEE reporting lines.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-5 sm:grid-cols-2 lg:grid-cols-6 dark:border-slate-800 dark:bg-slate-900"
      >
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Full name"
          required
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Email address"
          required
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Initial password (min 6 chars)"
          minLength={6}
          required
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <select
          value={role}
          onChange={(e) => setRole(e.target.value as UserRole)}
          disabled={currentUser?.role === 'MANAGER'}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="EMPLOYEE">EMPLOYEE</option>
          {currentUser?.role === 'ADMIN' && (
            <>
              <option value="MANAGER">MANAGER</option>
              <option value="ADMIN">ADMIN</option>
            </>
          )}
        </select>
        <select
          value={managerId}
          onChange={(e) => setManagerId(e.target.value)}
          disabled={currentUser?.role === 'MANAGER' || role !== 'EMPLOYEE'}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="">Reporting Manager</option>
          {managers.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
        <button
          type="submit"
          disabled={createMutation.isPending}
          className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <UserPlus className="h-4 w-4" /> Add User
        </button>
      </form>

      {isLoading ? (
        <div className="h-48 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/50">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Reporting Manager</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3 font-medium text-slate-900 dark:text-white">{u.name}</td>
                  <td className="px-4 py-3 text-slate-600 dark:text-slate-300">{u.email}</td>
                  <td className="px-4 py-3">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold dark:bg-slate-800">
                      {u.role}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-600 dark:text-slate-300">{u.manager_name || '—'}</td>
                  <td className="px-4 py-3 text-right">
                    {u.id !== currentUser?.id && (
                      <button
                        type="button"
                        onClick={() => setDeletingUser(u)}
                        className="rounded p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950"
                        title="Delete user"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deletingUser)}
        title="Delete User"
        message={`Remove ${deletingUser?.name} (${deletingUser?.email})?`}
        confirmLabel="Delete User"
        isLoading={deleteMutation.isPending}
        onCancel={() => setDeletingUser(null)}
        onConfirm={() => deletingUser && deleteMutation.mutate(deletingUser.id)}
      />
    </div>
  );
}
