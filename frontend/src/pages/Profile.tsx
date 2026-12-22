import { useEffect, useState } from "react";
import { npubCard, type NpubCard } from "@tollbooth-dpyc/web";
import {
  AccountPage,
  Avatar,
  LanguageChooser,
  NostrProfilePanel,
  useAppShell,
  useSession,
  useTour,
} from "@tollbooth-dpyc/web/react";
import TutorialSwitch from "../components/TutorialSwitch.tsx";
import { useT } from "../i18n/index.ts";

export default function Profile() {
  useTour("account", { ready: true });
  const { status } = useAppShell();
  const session = useSession();
  const t = useT();
  const [card, setCard] = useState<NpubCard | null>(null);

  useEffect(() => {
    let live = true;
    void npubCard(session.npub).then((next) => {
      if (live) setCard(next);
    });
    return () => {
      live = false;
    };
  }, [session.npub]);

  return (
    <div className="page">
      <AccountPage
        npub={session.npub}
        heading={null}
        profile={false}
        panels={{
          you: (
            <>
              {card && (
                <section className="card flex items-center gap-3 p-5">
                  <Avatar value={card.picture || undefined} size={40} />
                  <div className="min-w-0">
                    <p className="truncate font-medium">{card.name || session.npub}</p>
                    <p className="truncate font-mono text-xs text-[var(--tb-muted)]">{session.npub}</p>
                  </div>
                </section>
              )}
              <NostrProfilePanel npub={session.npub} />
              <section className="card p-5">
                <h2 className="text-lg font-medium">{t("profile.language")}</h2>
                <p className="mt-1 text-sm text-[var(--tb-muted)]">{t("profile.languageNote")}</p>
                <div className="mt-3">
                  <LanguageChooser classNames={{ root: "flex flex-wrap gap-2", chip: "chip", active: "chip chip-on" }} />
                </div>
              </section>
              <TutorialSwitch />
            </>
          ),
        }}
        theme={{ classNames: { chip: "chip", active: "chip chip-on" } }}
        timezone={{ classNames: { select: "field" } }}
        usage={{
          classNames: {
            root: "card p-5",
            header: "flex flex-wrap items-center justify-between gap-2",
            heading: "text-lg font-medium",
            chip: "chip",
            figures: "mt-3 flex flex-wrap gap-x-8 gap-y-2",
            value: "block text-2xl tabular-nums text-[var(--tb-accent)]",
            label: "text-xs text-[var(--tb-muted)]",
            subheading: "mt-4 mb-1 font-medium",
            list: "divide-y divide-[var(--tb-line)] text-sm",
            row: "flex flex-wrap justify-between gap-x-4 py-2",
          },
        }}
        build={{
          status,
          frontend: {
            version: __APP_VERSION__,
            commit: __BUILD_COMMIT__,
            builtAt: __BUILD_TIME__,
            source: "https://github.com/lonniev/agentic-pay-mcp",
          },
          classNames: {
            root: "card p-5",
            heading: "mb-2 text-lg font-medium",
            intro: "text-sm text-[var(--tb-muted)]",
            row: "flex flex-wrap gap-x-2 py-0.5 text-sm",
            label: "text-[var(--tb-muted)]",
            value: "font-mono text-xs leading-5",
            link: "underline",
          },
        }}
        onSignOut={session.signOut}
        classNames={{
          root: "grid gap-4",
          groupSummary: "mb-3 cursor-pointer text-lg font-semibold",
          groupBody: "grid grid-cols-[repeat(auto-fit,minmax(min(100%,26rem),1fr))] items-start gap-4",
          section: "card p-5",
          sectionHeading: "mb-1 text-lg font-medium",
          sectionIntro: "mb-3 text-sm text-[var(--tb-muted)]",
          sectionNote: "mt-2 text-sm text-[var(--tb-muted)]",
          actions: "card flex flex-wrap gap-2 p-5",
          signOut: "chip",
        }}
      />
    </div>
  );
}
