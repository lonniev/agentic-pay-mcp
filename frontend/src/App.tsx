import { lazy, Suspense, useEffect, useMemo, useState, type ReactNode } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { BookOpen, Clock, Coins, Link2, Plug, Receipt, Settings } from "lucide-react";
import {
  AppShell,
  SiteNav,
  TourProvider,
  matchesPath,
  useAppShell,
  useDebugLog,
  type SiteNavClassNames,
  type SiteNavItem,
} from "@tollbooth-dpyc/web/react";
import Welcome from "./pages/Welcome.tsx";
import SignIn from "./pages/SignIn.tsx";
import Guide from "./pages/Guide.tsx";
import Terminology from "./pages/Terminology.tsx";
import Sources from "./pages/Sources.tsx";
import { useT } from "./i18n/index.ts";
import { tours } from "./lib/tours.ts";

const Pending = lazy(() => import("./pages/Pending.tsx"));
const Receipts = lazy(() => import("./pages/Receipts.tsx"));
const Setup = lazy(() => import("./pages/Setup.tsx"));
const NwcConnections = lazy(() => import("./pages/NwcConnections.tsx"));
const Pairings = lazy(() => import("./pages/Pairings.tsx"));
const Profile = lazy(() => import("./pages/Profile.tsx"));
const WalletPage = lazy(() => import("./pages/Wallet.tsx"));
const Prices = lazy(() => import("./pages/Prices.tsx"));

const NAV: SiteNavClassNames = {
  root: "flex flex-wrap items-center gap-2",
  nav: "relative min-w-0 flex-1",
  list: "flex flex-wrap items-center gap-1",
  item: "chip",
  active: "chip chip-on",
  toggle: "chip",
  menu: "absolute left-0 right-0 top-full z-40 mt-1 rounded-xl border border-[var(--tb-line)] bg-[var(--tb-surface)] p-2 shadow-lg",
  menuItem: "chip w-full justify-start",
  menuItemActive: "chip chip-on w-full justify-start",
  end: "ml-auto flex flex-nowrap items-center gap-2",
  account: "relative",
  accountButton: "rounded-full",
  accountMenu:
    "absolute right-0 top-full z-40 mt-1 w-56 overflow-hidden rounded-xl border border-[var(--tb-line)] bg-[var(--tb-surface)] shadow-lg",
  accountHeader: "border-b border-[var(--tb-line)] px-3 py-2",
  accountHeading: "text-xs text-[var(--tb-muted)]",
  accountNpub: "break-all font-mono text-xs",
  accountLink: "block px-3 py-2 text-sm hover:bg-[var(--tb-surface-2)]",
  signOut: "block w-full px-3 py-2 text-left text-sm hover:bg-[var(--tb-surface-2)]",
};

function Brand() {
  const t = useT();
  const { session } = useAppShell();
  return (
    <Link to={session.signedIn ? "/pending" : "/"} className="flex shrink-0 items-center gap-2 font-semibold">
      <span className="inline-block h-2.5 w-2.5 rounded-full bg-[var(--tb-accent)]" aria-hidden />
      <span className="whitespace-nowrap">{t("app.brand")}</span>
    </Link>
  );
}

const FOLD_NAV = "(max-width: 767px)";

function useFoldedNav() {
  const [folded, setFolded] = useState(
    () => typeof window !== "undefined" && window.matchMedia(FOLD_NAV).matches,
  );
  useEffect(() => {
    const media = window.matchMedia(FOLD_NAV);
    const sync = () => setFolded(media.matches);
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);
  return folded;
}

function NavPills({
  items,
  pathname,
}: {
  items: readonly SiteNavItem[];
  pathname: string;
}) {
  return (
    <ul className="flex flex-nowrap items-center gap-1">
      {items.map((item) => {
        const on = matchesPath(pathname, item.href);
        return (
          <li key={item.href}>
            <Link
              to={item.href}
              className={on ? "chip chip-on" : "chip"}
              aria-current={on ? "page" : undefined}
            >
              {item.icon}
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function Nav() {
  const t = useT();
  const { session } = useAppShell();
  const { pathname } = useLocation();
  const folded = useFoldedNav();
  if (!session.signedIn) {
    return (
      <header className="border-b border-[var(--tb-line)] bg-[var(--tb-surface)] px-3 py-2 sm:px-4">
        <div className="flex flex-wrap items-center gap-2">
          <Brand />
          <nav className="order-last flex w-full flex-wrap items-center gap-1 sm:order-none sm:ml-auto sm:w-auto">
            <Link to="/guide" className={pathname === "/guide" ? "chip chip-on" : "chip"}>
              {t("nav.guide")}
            </Link>
            <Link to="/terminology" className={pathname === "/terminology" ? "chip chip-on" : "chip"}>
              {t("nav.terminology")}
            </Link>
            <Link to="/signin" className="chip chip-accent">
              {t("nav.signIn")}
            </Link>
          </nav>
        </div>
      </header>
    );
  }
  const left = [
    { href: "/pairings", label: t("nav.pairings"), icon: <Link2 size={16} aria-hidden /> },
    { href: "/nwc", label: t("nav.nwc"), icon: <Plug size={16} aria-hidden /> },
    { href: "/receipts", label: t("nav.receipts"), icon: <Receipt size={16} aria-hidden /> },
    { href: "/pending", label: t("nav.pending"), icon: <Clock size={16} aria-hidden /> },
  ];
  const right = [
    { href: "/guide", label: t("nav.guide"), icon: <BookOpen size={16} aria-hidden /> },
    { href: "/terminology", label: t("nav.terminology"), icon: <BookOpen size={16} aria-hidden /> },
    { href: "/setup", label: t("nav.setup"), icon: <Settings size={16} aria-hidden /> },
    { href: "/wallet", label: t("nav.wallet"), icon: <Coins size={16} aria-hidden /> },
  ];
  const account = {
    npub: session.npub,
    links: [{ href: "/profile", label: t("nav.profile") }],
    onSignOut: session.signOut,
  };
  return (
    <header className="border-b border-[var(--tb-line)] bg-[var(--tb-surface)] px-3 py-2 sm:px-4">
      {folded ? (
        <SiteNav
          brand={<Brand />}
          items={[...left, ...right]}
          isActive={(href) => matchesPath(pathname, href)}
          renderLink={({ href, ...p }) => <Link to={href} {...p} />}
          collapse={FOLD_NAV}
          account={account}
          classNames={NAV}
        />
      ) : (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <Brand />
          <nav aria-label="Main" className="flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-2">
            <NavPills items={left} pathname={pathname} />
            <div className="ml-auto">
              <NavPills items={right} pathname={pathname} />
            </div>
          </nav>
          <SiteNav
            items={[]}
            collapse={false}
            label="Account"
            account={account}
            classNames={{ ...NAV, root: "flex items-center", nav: "hidden" }}
          />
        </div>
      )}
    </header>
  );
}

function Footer() {
  const t = useT();
  const { status } = useAppShell();
  return (
    <footer className="border-t border-[var(--tb-line)] px-4 py-4 text-center text-xs text-[var(--tb-muted)]">
      <div>
        Agentic Pay v{__APP_VERSION__} · {__BUILD_COMMIT__}
        {status?.version ? ` · MCP ${status.version}` : ""}
      </div>
      <div className="mt-1 flex flex-wrap items-center justify-center gap-x-3 gap-y-1">
        <Link to="/guide" className="underline">
          {t("nav.guide")}
        </Link>
        <Link to="/terminology" className="underline">
          {t("nav.terminology")}
        </Link>
        <Link to="/sources" className="underline">
          {t("nav.sources")}
        </Link>
        <Link to="/prices" className="underline">
          {t("nav.prices")}
        </Link>
      </div>
      <div className="mt-1">{t("app.footer")}</div>
    </footer>
  );
}

function Guard({ children }: { children: ReactNode }) {
  const { session } = useAppShell();
  return session.signedIn ? children : <Navigate to="/signin" replace />;
}

function Site() {
  const t = useT();
  const { session, gate } = useAppShell();
  useDebugLog();
  const shown = useMemo(() => tours(t), [t]);
  return (
    <BrowserRouter>
      <TourProvider tours={shown}>
        <Nav />
        <main className="flex-1">
          <Suspense fallback={<p className="page muted text-sm">{t("app.loading")}</p>}>
            <Routes>
              <Route index element={session.signedIn ? <Navigate to="/pending" replace /> : <Welcome />} />
              <Route path="welcome" element={<Welcome signedIn={session.signedIn} />} />
              <Route
                path="signin"
                element={session.signedIn ? <Navigate to="/pending" replace /> : <SignIn gate={gate} />}
              />
              <Route path="guide" element={<Guide />} />
              <Route path="terminology" element={<Terminology />} />
              <Route path="sources" element={<Sources />} />
              <Route path="prices" element={<Prices />} />
              <Route
                path="pending"
                element={
                  <Guard>
                    <Pending />
                  </Guard>
                }
              />
              <Route
                path="receipts"
                element={
                  <Guard>
                    <Receipts />
                  </Guard>
                }
              />
              <Route
                path="setup"
                element={
                  <Guard>
                    <Setup />
                  </Guard>
                }
              />
              <Route
                path="nwc"
                element={
                  <Guard>
                    <NwcConnections />
                  </Guard>
                }
              />
              <Route
                path="pairings"
                element={
                  <Guard>
                    <Pairings />
                  </Guard>
                }
              />
              <Route
                path="policy"
                element={
                  <Guard>
                    <Navigate to="/pairings#default-policy" replace />
                  </Guard>
                }
              />
              <Route
                path="wallet"
                element={
                  <Guard>
                    <WalletPage />
                  </Guard>
                }
              />
              <Route
                path="profile"
                element={
                  <Guard>
                    <Profile />
                  </Guard>
                }
              />
              <Route path="*" element={<Navigate to={session.signedIn ? "/pending" : "/"} replace />} />
            </Routes>
          </Suspense>
        </main>
        <Footer />
      </TourProvider>
    </BrowserRouter>
  );
}

export default function App() {
  const t = useT();
  return (
    <AppShell theme="system" gateOptions={{ welcome: t("app.welcome") }} signedOut={() => <Site />}>
      {() => <Site />}
    </AppShell>
  );
}
