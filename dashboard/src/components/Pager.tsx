import { formatNumber } from "../format";

type Props = {
  page: number; // the current page, starting at 1
  pageCount: number;
  onPageChange: (page: number) => void;
};

// "← Previous   Page 2 of 4   Next →" buttons, shared by the Part 2 and Part 4 tables.
export default function Pager({ page, pageCount, onPageChange }: Props) {
  return (
    <div className="pager">
      <button className="button-secondary" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
        ← Previous
      </button>
      <span>
        Page {formatNumber(page)} of {formatNumber(pageCount)}
      </span>
      <button
        className="button-secondary"
        disabled={page >= pageCount}
        onClick={() => onPageChange(page + 1)}
      >
        Next →
      </button>
    </div>
  );
}
