import { PRODUCT_NAME } from "../brand";

/** The mark (streams that flow on) and the name. The browser tab uses public/favicon.svg. */
export function Brand() {
  return (
    <div className="brand">
      <svg
        className="brand__mark"
        width="24"
        height="24"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <path d="M3 6h9c4 0 3 6 9 6" />
        <path d="M3 12h7c4 0 5 6 11 6" opacity=".7" />
        <path d="M3 18h5" opacity=".45" />
      </svg>
      <span>{PRODUCT_NAME}</span>
    </div>
  );
}
