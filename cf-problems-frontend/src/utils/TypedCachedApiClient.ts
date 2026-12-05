import contests from "./contests.json";
import type { Contest } from "./contestTypes";

const STATIC_API_BASE_URL = "https://codeforces.com/api";

// Older crawler snapshots stored some difficulties as decimal strings.
const contestData: Contest[] = contests.map((contest) => ({
  ...contest,
  problems:
    contest.problems?.map((problem) => ({
      ...problem,
      rating: "rating" in problem ? Number(problem.rating) : undefined,
    })) ?? null,
}));
export const cachedContestArray = (): Contest[] => contestData;

type CachedRequest<T> = {
  request: Promise<T>;
  lastSuccess?: Promise<T>;
};

// Share in-flight requests across screens. Only the latest request can update
// the cache, and a failed refresh keeps the last successful response.
function cachedRequest<T>(
  cache: Map<string, CachedRequest<T>>,
  userId: string,
  refresh: boolean,
  load: () => Promise<T>,
  maxEntries = Infinity
) {
  const previous = cache.get(userId);
  if (!refresh && previous) {
    cache.delete(userId);
    cache.set(userId, previous);
    const { request, lastSuccess } = previous;
    return lastSuccess && request !== lastSuccess
      ? request.catch(() => lastSuccess)
      : request;
  }

  const request = load();
  const lastSuccess = previous?.lastSuccess;
  const entry: CachedRequest<T> = { request, lastSuccess };
  cache.delete(userId);
  cache.set(userId, entry);
  if (cache.size > maxEntries) {
    const oldest = cache.keys().next();
    if (!oldest.done) cache.delete(oldest.value);
  }
  void request.then(
    () => {
      if (cache.get(userId) === entry) entry.lastSuccess = request;
    },
    () => {
      if (cache.get(userId) !== entry) return;
      if (lastSuccess) {
        entry.request = lastSuccess;
      } else {
        cache.delete(userId);
      }
    }
  );
  return request;
}

export interface Submission {
  submissionId: number;
  creationTimeSeconds: number;
  problem: { contestId?: number; index: string; name: string; rating?: number };
  verdict?: string;
  programmingLanguage: string;
}

type ApiSubmission = Omit<Submission, "submissionId"> & { id: number };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isApiSubmission(value: unknown): value is ApiSubmission {
  if (!isRecord(value) || !isRecord(value.problem)) return false;
  const problem = value.problem;
  return (
    isFiniteNumber(value.id) &&
    isFiniteNumber(value.creationTimeSeconds) &&
    typeof value.programmingLanguage === "string" &&
    (value.verdict === undefined || typeof value.verdict === "string") &&
    (problem.contestId === undefined || isFiniteNumber(problem.contestId)) &&
    typeof problem.index === "string" &&
    typeof problem.name === "string" &&
    (problem.rating === undefined || isFiniteNumber(problem.rating))
  );
}

const MAX_CACHED_SUBMISSION_HANDLES = 5;
const submissionCache = new Map<string, CachedRequest<Submission[]>>();
export const cachedSubmissionHistory = (userId: string, refresh = false) =>
  cachedRequest(
    submissionCache,
    userId,
    refresh,
    async () => {
      const response = await fetch(
        STATIC_API_BASE_URL + "/user.status?handle=" + userId,
        { cache: refresh ? "no-store" : "default" }
      );
      const payload: unknown = await response.json();
      if (
        !response.ok ||
        !isRecord(payload) ||
        payload.status !== "OK" ||
        !Array.isArray(payload.result) ||
        !payload.result.every(isApiSubmission)
      ) {
        throw new Error("Failed to load Codeforces submissions");
      }

      return payload.result.map((entry) => ({
        creationTimeSeconds: entry.creationTimeSeconds,
        problem: entry.problem,
        verdict: entry.verdict,
        programmingLanguage: entry.programmingLanguage,
        submissionId: entry.id,
      }));
    },
    MAX_CACHED_SUBMISSION_HANDLES
  );

export const cachedUserSubmissions = async (
  userId: string,
  refresh = false
) => {
  const entries = await cachedSubmissionHistory(userId, refresh);
  const submissions = new Map<string, boolean>();
  for (const entry of entries) {
    const key = String(entry.problem.contestId) + entry.problem.index;
    submissions.set(
      key,
      Boolean(submissions.get(key)) || entry.verdict === "OK"
    );
  }
  return submissions;
};

type UserInfo = {
  userRating: number | undefined;
};

const userInfoCache = new Map<string, CachedRequest<UserInfo | null>>();
export const cachedUserInfo = (userId: string, refresh = false) =>
  cachedRequest(userInfoCache, userId, refresh, async () => {
    const response = await fetch(
      STATIC_API_BASE_URL + "/user.info?handles=" + userId,
      { cache: refresh ? "no-store" : "default" }
    );
    const payload: unknown = await response.json();
    if (
      isRecord(payload) &&
      payload.status === "FAILED" &&
      typeof payload.comment === "string" &&
      /not found/i.test(payload.comment)
    ) {
      return null;
    }
    if (
      !response.ok ||
      !isRecord(payload) ||
      payload.status !== "OK" ||
      !Array.isArray(payload.result) ||
      !isRecord(payload.result[0]) ||
      typeof payload.result[0].handle !== "string" ||
      !(
        payload.result[0].rating === undefined ||
        isFiniteNumber(payload.result[0].rating)
      )
    ) {
      throw new Error("Failed to load Codeforces user");
    }
    return { userRating: payload.result[0].rating };
  });
