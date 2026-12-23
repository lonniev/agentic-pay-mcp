import { tourTarget, useTourReplay, useTourSwitch } from "@tollbooth-dpyc/web/react";
import { useT } from "../i18n/index.ts";

export default function TutorialSwitch() {
  const tutorial = useTourSwitch();
  const replay = useTourReplay();
  const t = useT();
  return (
    <section className="card p-5" {...tourTarget("account.tutorial")}>
      <label className="flex items-start gap-3">
        <input
          type="checkbox"
          checked={tutorial.on}
          onChange={(e) => tutorial.setOn(e.target.checked)}
          className="mt-1 h-5 w-5 accent-[var(--tb-accent)]"
        />
        <span>
          <span className="block text-sm font-medium">{t("tutorial.title")}</span>
          <span className="mt-1 block text-xs leading-snug text-[var(--tb-muted)]">{t("tutorial.note")}</span>
        </span>
      </label>
      <button
        type="button"
        className="chip mt-3"
        onClick={() => {
          replay("welcome");
          replay("guide");
          replay("terminology");
          replay("sources");
          replay("pending");
          replay("receipts");
          replay("setup");
          replay("nwc");
          replay("pairings");
          replay("wallet");
          replay("account");
        }}
      >
        {t("tutorial.replay")}
      </button>
    </section>
  );
}
