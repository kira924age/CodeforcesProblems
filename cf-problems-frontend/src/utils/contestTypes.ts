export interface ContestProblem {
  index: string;
  name: string;
  rating?: number;
}

export interface Contest {
  id: number;
  type: string;
  name: string;
  problems: ContestProblem[] | null;
}
