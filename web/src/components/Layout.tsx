import { NavLink, Outlet } from "react-router";
import { AppShell, Brand, BRAND_LINK, navCls } from "@agentic/console-kit/shell";
import { Button } from "@agentic/console-kit/button";
import { useHealth } from "@/api/client";
import { useSession } from "@/auth/session";
import { Failed } from "./states";

const REPO = "https://github.com/hemantsadhwani/yantra-research-lab";
const PAGES = [
  ["/", "Try it"],
  ["/research", "Research"],
  ["/scorecard", "Scorecard"],
  ["/track-record", "Track record"],
] as const;

export function Layout() {
  const health = useHealth();
  const session = useSession();
  const env = health.data?.environment ?? "dev";
  const nav = (
    <>
      {PAGES.map(([to, name]) => (
        <NavLink key={to} to={to} end={to === "/"} className={navCls}>
          {name}
        </NavLink>
      ))}
      <a href={REPO} className={navCls({ isActive: false })}>
        Code
      </a>
      {session.status === "in" ? (
        <>
          <NavLink to="/my-studies" className={navCls}>
            My studies
          </NavLink>
          <Button type="button" variant="outline" size="sm" onClick={session.signOut}>
            Sign out {session.name}
          </Button>
        </>
      ) : null}
      {session.status === "out" ? (
        <Button type="button" variant="outline" size="sm" onClick={session.signIn}>
          Sign in
        </Button>
      ) : null}
    </>
  );
  const footer = (
    <p>
      {env === "prod" ? "Production" : "Development"} environment on AWS (Mumbai). Models on Amazon Bedrock: Gemma 3 12B and DeepSeek V3.2. Every
      market on Try it and Research is made up. For research and education, not investment advice.
    </p>
  );
  const brand = (
    <NavLink to="/" className={BRAND_LINK}>
      <Brand name="Yantra" env={env} />
    </NavLink>
  );
  return (
    <AppShell brand={brand} nav={nav} footer={footer}>
      {session.note ? (
        <div className="px-6 pt-4">
          <Failed>{session.note}</Failed>
        </div>
      ) : null}
      <Outlet />
    </AppShell>
  );
}
