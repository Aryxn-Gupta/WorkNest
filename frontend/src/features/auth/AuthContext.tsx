import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { worknestApi } from '../../services/worknestApi';
import type { User, Workspace } from '../../types/api';

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  activeWorkspaceId: number | null;
  setActiveWorkspaceId: (id: number | null) => void;
  workspaces: Workspace[];
  refreshWorkspaces: () => Promise<void>;
  refreshUser: () => Promise<void>;
  logout: () => Promise<void>;
  theme: 'light' | 'dark';
  toggleTheme: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<number | null>(null);
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    const saved = localStorage.getItem('worknest_theme');
    return saved === 'dark' ? 'dark' : 'light';
  });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    localStorage.setItem('worknest_theme', theme);
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'light' ? 'dark' : 'light'));
  }, []);

  const refreshWorkspaces = useCallback(async () => {
    try {
      const list = await worknestApi.listWorkspaces();
      setWorkspaces(list);
    } catch {
      setWorkspaces([]);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const me = await worknestApi.me();
      setUser(me);
      await refreshWorkspaces();
    } catch {
      setUser(null);
      setWorkspaces([]);
    } finally {
      setIsLoading(false);
    }
  }, [refreshWorkspaces]);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const logout = useCallback(async () => {
    try {
      await worknestApi.logout();
    } finally {
      setUser(null);
      setWorkspaces([]);
      setActiveWorkspaceId(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        activeWorkspaceId,
        setActiveWorkspaceId,
        workspaces,
        refreshWorkspaces,
        refreshUser,
        logout,
        theme,
        toggleTheme,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
