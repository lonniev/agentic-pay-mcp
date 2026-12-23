/** Tollbooth credits for this operator. Lightning spending stays in the patron's own sub-wallet. */

import { Link } from "react-router-dom";
import { Wallet, useTour } from "@tollbooth-dpyc/web/react";
import { useT } from "../i18n/index.ts";

export default function WalletPage() {
  useTour("wallet");
  const t = useT();
  return (
    <div className="page grid gap-3">
      <section className="card grid gap-2 p-5">
        <h1 className="text-2xl font-semibold">{t("wallet.title")}</h1>
        <p className="text-sm leading-relaxed">{t("wallet.holds")}</p>
        <p className="text-sm leading-relaxed">{t("wallet.spend")}</p>
        <p className="text-sm">
          <Link to="/prices" className="underline">
            {t("wallet.prices")}
          </Link>
        </p>
      </section>
      <Wallet />
    </div>
  );
}
