import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, FolderPlus, Trash2, UserPlus, Users } from 'lucide-react';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { useToast } from '../../components/ui/ToastProvider';
import { worknestApi } from '../../services/worknestApi';
import type { Workspace, WorkspaceRole } from '../../types/api';
import { useAuth } from '../auth/AuthContext';

export function WorkspacesPage() {
  const { workspaces, activeWorkspaceId, setActiveWorkspaceId, refreshWorkspaces } = useAuth();
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [selectedWs, setSelectedWs] = useState<Workspace | null>(null);
  const [memberEmail, setMemberEmail] = useState('');
  const [memberRole, setMemberRole] = useState<WorkspaceRole>('MEMBER');
  const [deletingWs, setDeletingWs] = useState<Workspace | null>(null);

  const { data: members = [] } = useQuery({
    queryKey: ['workspace-members', selectedWs?.id],
    queryFn: () => worknestApi.listWorkspaceMembers(selectedWs!.id),
    enabled: Boolean(selectedWs),
  });

  const createMutation = useMutation({
    mutationFn: () => worknestApi.createWorkspace({ name: name.trim(), description: description.trim() || null }),
    onSuccess: async (ws) => {
      setName('');
      setDescription('');
      await refreshWorkspaces();
      setActiveWorkspaceId(ws.id);
      showToast(`Workspace "${ws.name}" created`);
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Failed to create workspace', 'error'),
  });

  const addMemberMutation = useMutation({
    mutationFn: () =>
      worknestApi.addWorkspaceMember(selectedWs!.id, {
        email: memberEmail.trim(),
        role: memberRole,
      }),
    onSuccess: () => {
      setMemberEmail('');
      void queryClient.invalidateQueries({ queryKey: ['workspace-members', selectedWs?.id] });
      showToast('Member added to workspace');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Could not add member', 'error'),
  });

  const updateRoleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: number; role: WorkspaceRole }) =>
      worknestApi.updateWorkspaceMemberRole(selectedWs!.id, userId, role),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['workspace-members', selectedWs?.id] });
      showToast('Member role updated');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Role update failed', 'error'),
  });

  const deleteWsMutation = useMutation({
    mutationFn: (id: number) => worknestApi.deleteWorkspace(id),
    onSuccess: async () => {
      if (deletingWs && activeWorkspaceId === deletingWs.id) {
        setActiveWorkspaceId(null);
      }
      if (deletingWs && selectedWs?.id === deletingWs.id) {
        setSelectedWs(null);
      }
      setDeletingWs(null);
      await refreshWorkspaces();
      showToast('Workspace deleted');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Delete failed', 'error'),
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    if (name.trim().length >= 2) createMutation.mutate();
  };

  const handleAddMember = (e: FormEvent) => {
    e.preventDefault();
    if (memberEmail.trim()) addMemberMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Workspaces</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Create isolated team workspaces and manage OWNER, ADMIN, MANAGER, and MEMBER permissions.
        </p>
      </div>

      <form
        onSubmit={handleCreate}
        className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-5 sm:grid-cols-3 dark:border-slate-800 dark:bg-slate-900"
      >
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Workspace name (e.g. Core Platform)"
          required
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <input
          type="text"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Description (optional)"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <button
          type="submit"
          disabled={createMutation.isPending}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <FolderPlus className="h-4 w-4" /> Create Workspace
        </button>
      </form>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {workspaces.map((ws) => {
          const isActive = activeWorkspaceId === ws.id;
          return (
            <div
              key={ws.id}
              className={`rounded-xl border p-5 transition-colors ${
                isActive
                  ? 'border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/20'
                  : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="font-semibold text-slate-900 dark:text-white">{ws.name}</h2>
                  <p className="text-xs text-slate-500 mt-0.5">{ws.description || ws.slug}</p>
                </div>
                <span className="rounded bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                  {ws.current_user_role}
                </span>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setActiveWorkspaceId(isActive ? null : ws.id)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  <Check className="h-3.5 w-3.5" /> {isActive ? 'Active' : 'Select'}
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedWs(ws)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  <Users className="h-3.5 w-3.5" /> Members
                </button>
                {ws.current_user_role === 'OWNER' && (
                  <button
                    type="button"
                    onClick={() => setDeletingWs(ws)}
                    className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 dark:border-red-900 dark:hover:bg-red-950"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Delete
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {selectedWs && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              Members — {selectedWs.name}
            </h2>
            <button
              type="button"
              onClick={() => setSelectedWs(null)}
              className="text-xs text-slate-500 hover:underline"
            >
              Close
            </button>
          </div>

          {(selectedWs.current_user_role === 'OWNER' || selectedWs.current_user_role === 'ADMIN') && (
            <form onSubmit={handleAddMember} className="flex flex-col gap-2 sm:flex-row">
              <input
                type="email"
                value={memberEmail}
                onChange={(e) => setMemberEmail(e.target.value)}
                placeholder="Invite existing user by email"
                required
                className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <select
                value={memberRole}
                onChange={(e) => setMemberRole(e.target.value as WorkspaceRole)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="MEMBER">MEMBER</option>
                <option value="MANAGER">MANAGER</option>
                <option value="ADMIN">ADMIN</option>
              </select>
              <button
                type="submit"
                disabled={addMemberMutation.isPending}
                className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                <UserPlus className="h-4 w-4" /> Add Member
              </button>
            </form>
          )}

          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {members.map((m) => (
              <div key={m.id} className="flex items-center justify-between py-2.5 text-sm">
                <div>
                  <span className="font-medium text-slate-900 dark:text-white">{m.user_name}</span>{' '}
                  <span className="text-slate-500">({m.user_email})</span>
                </div>
                {selectedWs.current_user_role === 'OWNER' && m.role !== 'OWNER' ? (
                  <select
                    value={m.role}
                    onChange={(e) =>
                      updateRoleMutation.mutate({
                        userId: m.user_id,
                        role: e.target.value as WorkspaceRole,
                      })
                    }
                    className="rounded border border-slate-200 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="MEMBER">MEMBER</option>
                    <option value="MANAGER">MANAGER</option>
                    <option value="ADMIN">ADMIN</option>
                  </select>
                ) : (
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold dark:bg-slate-800">
                    {m.role}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deletingWs)}
        title="Delete Workspace"
        message={`Delete "${deletingWs?.name}" and all its workspace-scoped tasks?`}
        confirmLabel="Delete Workspace"
        isLoading={deleteWsMutation.isPending}
        onCancel={() => setDeletingWs(null)}
        onConfirm={() => deletingWs && deleteWsMutation.mutate(deletingWs.id)}
      />
    </div>
  );
}
