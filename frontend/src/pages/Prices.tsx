/** Live fares from the operator's pricing model. Free, so a visitor may read them. */

import { PriceSheet } from "@tollbooth-dpyc/web/react";
import { useT } from "../i18n/index.ts";

export default function Prices() {
  const t = useT();
  return (
    <div className="page">
      <PriceSheet heading={t("prices.title")} />
    </div>
  );
}
