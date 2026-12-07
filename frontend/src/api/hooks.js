import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import { qs } from "@/lib/utils";

export function useApi(path, params, options = {}) {
  const url = path ? path + qs(params) : null;
  return useQuery({ queryKey: [url], queryFn: () => api(url), enabled: !!url, ...options });
}

export function useApiMutation(fn, { invalidate = [], onSuccess, onError } = {}) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data, vars) => {
      invalidate.forEach((k) => qc.invalidateQueries({ predicate: (q) => String(q.queryKey[0] || "").startsWith(k) }));
      onSuccess && onSuccess(data, vars);
    },
    onError,
  });
}

export function useTask(taskId, { onDone } = {}) {
  return useQuery({
    queryKey: ["task", taskId],
    queryFn: () => api(`/tasks/${taskId}`),
    enabled: !!taskId,
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      if (s && !["queued", "running"].includes(s)) {
        onDone && onDone(q.state.data);
        return false;
      }
      return 1000;
    },
  });
}
