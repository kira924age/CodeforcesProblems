import {
  cachedContestArray,
  cachedSubmissionHistory,
  cachedUserInfo,
  cachedUserSubmissions,
} from "./TypedCachedApiClient";

test("preserves the last submissions when a refresh fails across a screen change", async () => {
  const handle = "refresh-failure";
  const entry = {
    id: 1,
    creationTimeSeconds: 1,
    problem: { contestId: 100, index: "A", name: "Problem" },
    verdict: "OK",
    programmingLanguage: "C++",
  };
  const fetchMock = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ status: "OK", result: [entry] }))
    .mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValueOnce(Response.json({ status: "OK", result: [] }));

  try {
    const initial = await cachedSubmissionHistory(handle);
    const refresh = cachedUserSubmissions(handle, true);
    const duringRefresh = cachedSubmissionHistory(handle);

    await expect(refresh).rejects.toThrow("offline");
    await expect(duringRefresh).resolves.toBe(initial);
    await expect(cachedUserSubmissions(handle)).resolves.toEqual(
      new Map([["100A", true]])
    );
    expect(fetchMock).toHaveBeenCalledTimes(2);

    await expect(cachedUserSubmissions(handle, true)).resolves.toEqual(
      new Map()
    );
    await expect(cachedSubmissionHistory(handle)).resolves.toEqual([]);
    expect(fetchMock).toHaveBeenCalledTimes(3);
  } finally {
    fetchMock.mockRestore();
  }
});

test("preserves the profile when refreshing it fails", async () => {
  const handle = "profile-refresh-failure";
  const fetchMock = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(
      Response.json({ status: "OK", result: [{ handle, rating: 1200 }] })
    )
    .mockRejectedValueOnce(new Error("offline"));

  try {
    const profile = await cachedUserInfo(handle);
    await expect(cachedUserInfo(handle, true)).rejects.toThrow("offline");
    await expect(cachedUserInfo(handle)).resolves.toBe(profile);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  } finally {
    fetchMock.mockRestore();
  }
});

test("evicts the least recently used submission history at the handle limit", async () => {
  const fetchMock = vi
    .spyOn(globalThis, "fetch")
    .mockImplementation(async () =>
      Response.json({ status: "OK", result: [] })
    );

  try {
    for (const handle of ["alice", "bob", "carol", "dave", "eve"]) {
      await cachedSubmissionHistory(handle);
    }
    await cachedSubmissionHistory("alice");
    await cachedSubmissionHistory("frank");
    await cachedSubmissionHistory("alice");
    expect(fetchMock).toHaveBeenCalledTimes(6);

    await cachedSubmissionHistory("bob");
    expect(fetchMock).toHaveBeenCalledTimes(7);
    expect(fetchMock).toHaveBeenLastCalledWith(
      "https://codeforces.com/api/user.status?handle=bob",
      { cache: "default" }
    );
  } finally {
    fetchMock.mockRestore();
  }
});

test("normalizes historical difficulty strings without filling missing ratings", () => {
  const contests = cachedContestArray();
  const problems = contests.flatMap((contest) => contest.problems ?? []);
  expect(problems.some((problem) => problem.rating === undefined)).toBe(true);
  expect(
    problems
      .filter((problem) => problem.rating !== undefined)
      .every(
        (problem) =>
          typeof problem.rating === "number" && Number.isFinite(problem.rating)
      )
  ).toBe(true);
});

test("accepts submissions without optional rating, verdict and contest ID", async () => {
  const entry = {
    id: 12,
    creationTimeSeconds: 100,
    problem: { index: "A", name: "Unrated problem" },
    programmingLanguage: "C++",
  };
  const fetchMock = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ status: "OK", result: [entry] }));
  try {
    await expect(cachedSubmissionHistory("optional-fields")).resolves.toEqual([
      {
        submissionId: 12,
        creationTimeSeconds: 100,
        problem: entry.problem,
        programmingLanguage: "C++",
        verdict: undefined,
      },
    ]);
  } finally {
    fetchMock.mockRestore();
  }
});

test.each([
  null,
  { status: "FAILED", result: [] },
  { status: "OK", result: {} },
  { status: "OK", result: [null] },
  {
    status: "OK",
    result: [
      {
        id: "12",
        creationTimeSeconds: 1,
        problem: { index: "A", name: "Problem" },
        programmingLanguage: "C++",
      },
    ],
  },
  {
    status: "OK",
    result: [
      {
        id: 12,
        creationTimeSeconds: 1,
        problem: { index: "A", name: "Problem", rating: "1200" },
        programmingLanguage: "C++",
      },
    ],
  },
])(
  "rejects malformed submission responses and allows retry: %j",
  async (payload) => {
    const handle = `invalid-response-${JSON.stringify(payload)}`;
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json(payload))
      .mockResolvedValueOnce(Response.json({ status: "OK", result: [] }));
    try {
      await expect(cachedSubmissionHistory(handle)).rejects.toThrow(
        "Failed to load Codeforces submissions"
      );
      await expect(cachedSubmissionHistory(handle)).resolves.toEqual([]);
      expect(fetchMock).toHaveBeenCalledTimes(2);
    } finally {
      fetchMock.mockRestore();
    }
  }
);

test.each([
  [
    { status: "OK", result: [{ handle: "unrated" }] },
    { userRating: undefined },
  ],
  [
    {
      status: "FAILED",
      comment: "handles: User with handle missing not found",
    },
    null,
  ],
])("handles unrated and missing users: %j", async (payload, expected) => {
  const fetchMock = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json(payload));
  try {
    await expect(cachedUserInfo("optional-rating", true)).resolves.toEqual(
      expected
    );
  } finally {
    fetchMock.mockRestore();
  }
});

test.each([
  null,
  { status: "OK", result: [] },
  { status: "OK", result: [{}] },
  { status: "OK", result: [{ handle: "wrong-rating", rating: "1200" }] },
  { status: "FAILED", comment: 123 },
])("rejects malformed user responses: %j", async (payload) => {
  const fetchMock = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json(payload));
  try {
    await expect(cachedUserInfo("malformed-user", true)).rejects.toThrow(
      "Failed to load Codeforces user"
    );
  } finally {
    fetchMock.mockRestore();
  }
});
