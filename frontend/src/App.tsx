import { lazy, Suspense, useMemo, type ReactNode } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Clock, Receipt, Settings, Shield, User } from "lucide-react";
import {
  AppShell,
  SiteNav,
  TourProvider,
  matchesPath,
  useAppShell,
  useDebugLog,
  type SiteNavClassNames,
} from "@tollbooth-dpyc/web/react";
import SignedOut from "./pages/SignedOut.tsx";
import { useT } from "./i18n/index.ts";
import { tours } from "./lib/tours.ts";

const Pending = lazy(() => import("./pages/Pending.tsx"));
const Receipts = lazy(() => import("./pages/Receipts.tsx"));
const Setup = lazy(() => import("./pages/Setup.tsx"));
const Policy = lazy(() => import("./pages/Policy.tsx"));
const Profile = lazy(() => import("./pages/Profile.tsx"));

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
  end: "ml-auto flex items-center gap-2",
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
  return (
    <Link to="/pending" className="flex shrink-0 items-center gap-2 font-semibold">
      <span className="inline-block h-2.5 w-2.5 rounded-full bg-[var(--tb-accent)]" aria-hidden />
      <span className="whitespace-nowrap">{t("app.brand")}</span>
    </Link>
  );
}

function Nav() {
  const t = useT();
  const { session } = useAppShell();
  const { pathname } = useLocation();
  const items = [
    { href: "/pending", label: t("nav.pending"), icon: <Clock size={16} aria-hidden /> },
    { href: "/receipts", label: t("nav.receipts"), icon: <Receipt size={16} aria-hidden /> },
    { href: "/setup", label: t("nav.setup"), icon: <Settings size={16} aria-hidden /> },
    { href: "/policy", label: t("nav.policy"), icon: <Shield size={16} aria-hidden /> },
    { href: "/profile", label: t("nav.profile"), icon: <User size={16} aria-hidden /> },
  ];
  return (
    <header className="border-b border-[var(--tb-line)] bg-[var(--tb-surface)] px-3 py-2 sm:px-4">
      <SiteNav
        brand={<Brand />}
        items={items}
        isActive={(href) => matchesPath(pathname, href)}
        renderLink={({ href, ...p }) => <Link to={href} {...p} />}
        collapse="(max-width: 767px)"
        account={{
          npub: session.npub,
          links: [{ href: "/profile", label: t("nav.profile") }],
          onSignOut: session.signOut,
        }}
        classNames={NAV}
      />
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
      <div className="mt-1">{t("app.footer")}</div>
    </footer>
  );
}

function Guard({ children }: { children: ReactNode }) {
  const { session } = useAppShell();
  return session.signedIn ? children : <Navigate to="/" replace />;
}

function Site() {
  const t = useT();
  useDebugLog();
  const shown = useMemo(() => tours(t), [t]);
  return (
    <BrowserRouter>
      <TourProvider tours={shown}>
        <Nav />
        <main className="flex-1">
          <Suspense fallback={<p className="page muted text-sm">{t("app.loading")}</p>}>
            <Routes>
              <Route index element={<Navigate to="/pending" replace />} />
              <Route path="pending" element={<Guard><Pending /></Guard>} />
              <Route path="receipts" element={<Guard><Receipts /></Guard>} />
              <Route path="setup" element={<Guard><Setup /></Guard>} />
              <Route path="policy" element={<Guard><Policy /></Guard>} />
              <Route path="profile" element={<Guard><Profile /></Guard>} />
              <Route path="*" element={<Navigate to="/pending" replace />} />
            </Routes>
          </Suspense>
        </main>
        <Footer />
      </TourProvider>
    </BrowserRouter>
  );
}

function SignedOutSite() {
  const { gate } = useAppShell();
  const t = useT();
  const shown = useMemo(() => tours(t), [t]);
  return (
    <TourProvider tours={shown}>
      <SignedOut gate={gate} />
    </TourProvider>
  );
}

export default function App() {
  const t = useT();
  return (
    <AppShell
      theme="system"
      gateOptions={{ welcome: t("app.welcome") }}
      signedOut={() => <SignedOutSite />}
    >
      {() => <Site />}
    </AppShell>
  );
}
