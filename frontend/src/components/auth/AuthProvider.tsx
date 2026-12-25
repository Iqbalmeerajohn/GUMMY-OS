"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  type ReactNode,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { setAuthTokenProvider, setOnUnauthorized } from "@/lib/api/client";
import { endSession, SESSION_KEY } from "@/lib/auth/endSession";
import {
  clearSession,
  fetchProfile,
  getAccessToken,
  getRefreshToken,
  signOut as revokeSession,
  type AuthUser,
} from "@/lib/auth/session";
import { onlineCopy } from "@/lib/env";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  signOut: () => Promise<void>;
  /** Re-read the session from the backend (after login or OAuth callback). */
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

// Feed the API client a token getter once, at module scope. It is stateless and
// reads storage on each call, so it never goes stale — doing this in an effect
// would leave the first render's requests unauthenticated.
setAuthTokenProvider(() => getAccessToken());

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();

  // The session is server state, so it is fetched like server state. A 200 with
  // owner mode on means the backend signed us in without a token, which is the
  // intended local single-user experience.
  const { data, isPending, refetch } = useQuery({
    queryKey: SESSION_KEY,
    queryFn: fetchProfile,
    staleTime: Infinity,
    // A sleeping free server takes about a minute to wake. Giving up sooner
    // would show the signed-out page to someone who is signed in.
    retry: (failures) =>
      onlineCopy && getRefreshToken() !== null && failures < 30,
    retryDelay: 3000,
  });

  const refresh = useCallback(async () => {
    await refetch();
  }, [refetch]);

  // The server refused a request: signed out in another tab, or the session
  // ended. Ask who is signed in, so the screen stops pretending.
  useEffect(() => {
    setOnUnauthorized(() => {
      void refetch({ cancelRefetch: false }).then((result) => {
        if (!result.data) endSession(queryClient);
      });
    });
    return () => setOnUnauthorized(null);
  }, [refetch, queryClient]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user: data ?? null,
      loading: isPending,
      refresh,
      signOut: async () => {
        await revokeSession();
        clearSession();
        endSession(queryClient);
      },
    }),
    [data, isPending, refresh, queryClient],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>");
  return ctx;
}
