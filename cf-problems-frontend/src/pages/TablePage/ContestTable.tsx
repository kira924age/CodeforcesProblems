import React from "react";
import Pagination from "../../components/ui/Pagination";
import EmptyState from "../../components/feedback/EmptyState";
import "./ContestTable.css";

import {
  makeContestColumns,
  makeContestTable,
  filterProblems,
} from "./contestTableUtils";

import { useLocalStorage, isPositiveInteger } from "../../utils/localStorage";

import { cachedContestArray } from "../../utils/TypedCachedApiClient";

import ErrorMessage from "./ErrorMessage";

interface ContestTableProps {
  name: string;
  isShowDifficulty: boolean;
  isReverseOrder: boolean;
  submissions: Map<string, boolean>;
  isFetchFailure: boolean;
}

const ContestTable: React.FC<ContestTableProps> = (props) => {
  const [page, setPage] = React.useState(1);
  const { submissions, isFetchFailure } = props;
  const [pageSize, setPageSize] = useLocalStorage(
    "pageSize",
    50,
    isPositiveInteger
  );

  const allProblems = cachedContestArray();
  let problemData = filterProblems(props.name, allProblems);

  if (props.isReverseOrder) {
    problemData = [...problemData].reverse();
  }

  const current = Math.min(
    page,
    Math.max(1, Math.ceil(problemData.length / pageSize))
  );
  const start = (current - 1) * pageSize;
  const visibleContests = problemData.slice(start, start + pageSize);
  const contestTable = makeContestTable(
    visibleContests,
    props.isShowDifficulty,
    submissions
  );

  const columns = makeContestColumns(props.name).filter(
    ({ dataIndex }) =>
      dataIndex === "name" ||
      contestTable.some((row) => row[dataIndex] !== undefined)
  );

  return (
    <React.Fragment>
      <h2 id="contest-heading" className="contest-heading">
        {props.name}
      </h2>
      {isFetchFailure && <ErrorMessage />}
      <div className="contest-table-scroll">
        <table className="contest-table" aria-labelledby="contest-heading">
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column.dataIndex} scope="col">
                  {column.title}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {contestTable.map((row) => (
              <tr key={row.key}>
                {columns.map((column) => (
                  <td key={column.dataIndex}>{row[column.dataIndex]}</td>
                ))}
              </tr>
            ))}
            {contestTable.length === 0 && (
              <tr className="contest-table-empty">
                <td colSpan={columns.length}>
                  <EmptyState />
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <Pagination
        className="contest-pagination"
        current={current}
        pageSize={pageSize}
        pageSizeOptions={[10, 20, 50, 100, 150]}
        total={problemData.length}
        alwaysShowPageSize
        onChange={(next, size) => {
          setPage(next);
          setPageSize(size);
        }}
      />
    </React.Fragment>
  );
};

export default ContestTable;
