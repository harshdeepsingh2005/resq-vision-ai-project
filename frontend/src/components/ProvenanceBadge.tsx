import React from "react";

interface Props {
  value: string;
}

export const ProvenanceBadge: React.FC<Props> = ({ value }) => {
  const normalized = value.toLowerCase();
  let cls = "badge badge-neutral";

  if (normalized === "model_predicted") {
    cls = "badge badge-model";
  } else if (normalized === "human_verified" || normalized === "approved" || normalized === "completed" || normalized === "confirmed") {
    cls = "badge badge-verified";
  } else if (
    normalized === "needs_review" ||
    normalized === "uncertain" ||
    normalized === "assumption" ||
    normalized === "unknown" ||
    normalized === "unverified" ||
    normalized === "pending"
  ) {
    cls = "badge badge-uncertain";
  } else if (normalized === "incorrect" || normalized === "rejected" || normalized === "failed") {
    cls = "badge badge-danger";
  }

  return <span className={cls}>{value}</span>;
};

