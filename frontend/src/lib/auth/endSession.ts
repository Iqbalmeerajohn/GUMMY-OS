import type { QueryClient } from "@tanstack/react-query";

export const SESSION_KEY = ["auth", "session"] as const;

/**
 * Forget the signed-in account and everything cached for it.
 *
 * Not `queryClient.clear()`: that also drops the session query the screen is
 * watching, so the screen never hears about the sign-out and the chat stays
 * open with every request refused.
 */
export function endSession(queryClient: QueryClient): void {
  queryClient.setQueryData(SESSION_KEY, null);
  queryClient.removeQueries({
    predicate: (query) => query.queryKey[0] !== SESSION_KEY[0],
  });
  queryClient.getMutationCache().clear();
}
