import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, Paperclip, Send, X } from 'lucide-react';
import { PriorityBadge, StatusBadge } from '../../components/ui/StatusBadge';
import { useToast } from '../../components/ui/ToastProvider';
import { worknestApi } from '../../services/worknestApi';
import type { Task } from '../../types/api';

interface TaskDetailModalProps {
  task: Task | null;
  onClose: () => void;
}

export function TaskDetailModal({ task, onClose }: TaskDetailModalProps) {
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const [commentText, setCommentText] = useState('');

  const taskId = task?.id ?? 0;

  const { data: comments = [] } = useQuery({
    queryKey: ['task-comments', taskId],
    queryFn: () => worknestApi.listTaskComments(taskId),
    enabled: Boolean(task),
  });

  const { data: attachments = [] } = useQuery({
    queryKey: ['task-attachments', taskId],
    queryFn: () => worknestApi.listTaskAttachments(taskId),
    enabled: Boolean(task),
  });

  const { data: activities = [] } = useQuery({
    queryKey: ['task-activities', taskId],
    queryFn: () => worknestApi.listTaskActivities(taskId),
    enabled: Boolean(task),
  });

  const addCommentMutation = useMutation({
    mutationFn: (content: string) => worknestApi.addTaskComment(taskId, content),
    onSuccess: () => {
      setCommentText('');
      void queryClient.invalidateQueries({ queryKey: ['task-comments', taskId] });
      void queryClient.invalidateQueries({ queryKey: ['task-activities', taskId] });
      showToast('Comment posted');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Failed to post comment', 'error'),
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => worknestApi.uploadTaskAttachment(taskId, file),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['task-attachments', taskId] });
      void queryClient.invalidateQueries({ queryKey: ['task-activities', taskId] });
      showToast('File attached securely');
    },
    onError: (err) => showToast(err instanceof Error ? err.message : 'Upload failed', 'error'),
  });

  if (!task) return null;

  const handleCommentSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = commentText.trim();
    if (trimmed) addCommentMutation.mutate(trimmed);
  };

  const handleDownload = async (attachmentId: number, filename: string) => {
    try {
      const blob = await worknestApi.downloadAttachmentBlob(task.id, attachmentId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Download failed', 'error');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-xs">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-start justify-between border-b border-slate-200 p-5 dark:border-slate-800">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-slate-400">#{task.id}</span>
              <StatusBadge status={task.status} />
              <PriorityBadge priority={task.priority} />
            </div>
            <h2 className="mt-1.5 text-lg font-bold text-slate-900 dark:text-white">{task.title}</h2>
            {task.description && (
              <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{task.description}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close task details"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto p-5">
          {/* Comments */}
          <section>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Comments</h3>
            <div className="mt-2 space-y-2">
              {comments.length === 0 ? (
                <p className="text-xs text-slate-500">No comments yet.</p>
              ) : (
                comments.map((c) => (
                  <div key={c.id} className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-800/70">
                    <div className="flex items-center justify-between text-xs text-slate-500">
                      <span className="font-semibold text-slate-800 dark:text-slate-200">{c.author_name || 'User'}</span>
                      <span>{new Date(c.created_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1 text-slate-700 dark:text-slate-300">{c.content}</p>
                  </div>
                ))
              )}
            </div>
            <form onSubmit={handleCommentSubmit} className="mt-3 flex gap-2">
              <input
                type="text"
                value={commentText}
                onChange={(e) => setCommentText(e.target.value)}
                placeholder="Write a comment..."
                className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="submit"
                disabled={addCommentMutation.isPending}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                Post
              </button>
            </form>
          </section>

          {/* Attachments */}
          <section>
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Attachments</h3>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
                <Paperclip className="h-3.5 w-3.5" />
                <span>{uploadMutation.isPending ? 'Uploading...' : 'Attach File'}</span>
                <input
                  type="file"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) uploadMutation.mutate(file);
                    e.target.value = '';
                  }}
                />
              </label>
            </div>
            <div className="mt-2 space-y-2">
              {attachments.length === 0 ? (
                <p className="text-xs text-slate-500">No attachments uploaded.</p>
              ) : (
                attachments.map((att) => (
                  <div
                    key={att.id}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-800"
                  >
                    <div>
                      <p className="font-medium text-slate-800 dark:text-slate-200">{att.original_filename}</p>
                      <p className="text-xs text-slate-500">
                        {att.content_type} • {(att.size_bytes / 1024).toFixed(1)} KB
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDownload(att.id, att.original_filename)}
                      className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </button>
                  </div>
                ))
              )}
            </div>
          </section>

          {/* Activity History */}
          <section>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Immutable Activity History</h3>
            <ul className="mt-2 space-y-1.5">
              {activities.map((a) => (
                <li key={a.id} className="text-xs text-slate-600 dark:text-slate-400">
                  <strong className="text-slate-800 dark:text-slate-200">{a.action}</strong> by{' '}
                  {a.actor_name || 'System'} — {a.details}{' '}
                  <span className="text-slate-400">({new Date(a.created_at).toLocaleString()})</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
