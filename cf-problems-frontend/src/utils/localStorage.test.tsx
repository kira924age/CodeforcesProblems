import { cleanup, renderHook, act } from "@testing-library/react";
import {
  useLocalStorage,
  isBoolean,
  isPositiveInteger,
  isString,
} from "./localStorage";

afterEach(() => {
  cleanup();
  localStorage.clear();
});

test.each(["not json", "null", "[]", "{}", '"true"', "1"])(
  "falls back instead of exposing an invalid saved boolean: %s",
  (saved) => {
    localStorage.setItem("setting", saved);
    const { result } = renderHook(() =>
      useLocalStorage("setting", false, isBoolean)
    );
    expect(result.current[0]).toBe(false);
  }
);

test.each(["0", "-1", "1.5", '"50"'])(
  "rejects invalid page sizes: %s",
  (saved) => {
    localStorage.setItem("pageSize", saved);
    const { result } = renderHook(() =>
      useLocalStorage("pageSize", 50, isPositiveInteger)
    );
    expect(result.current[0]).toBe(50);
  }
);

test("restores typed preferences and persists functional state updates", () => {
  localStorage.setItem("pageSize", "20");
  const { result } = renderHook(() =>
    useLocalStorage("pageSize", 50, isPositiveInteger)
  );
  expect(result.current[0]).toBe(20);
  act(() => result.current[1]((previous) => previous + 10));
  expect(result.current[0]).toBe(30);
  expect(localStorage.getItem("pageSize")).toBe("30");
  const { result: category } = renderHook(() =>
    useLocalStorage("category", "All Contests", isString)
  );
  act(() => category.current[1]("ICPC"));
  expect(localStorage.getItem("category")).toBe('"ICPC"');
});
