import { useQuery } from '@tanstack/react-query';
import { getJob, JobResponse } from '../api/jobs';

export function useJobPolling(jobId: string | null) {
  return useQuery<JobResponse>({
    queryKey: ['job', jobId],
    queryFn: () => getJob(jobId as string),
    enabled: jobId !== null,
    refetchInterval: (query) => {
      const data = query.state.data as JobResponse | undefined;
      if (!data) return 1000;
      if (data.status === 'done' || data.status === 'failed') return false;
      return data.nextPollMs ?? 1000;
    },
    refetchIntervalInBackground: false,
    retry: false,
  });
}
