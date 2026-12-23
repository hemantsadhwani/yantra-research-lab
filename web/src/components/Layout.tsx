import { NavLink, Outlet } from "react-router";
import { AppShell, Brand, BRAND_LINK, navCls } from "@agentic/console-kit/shell";
import { useHealth } from "@/api/client";

const REPO = "https://github.com/hemantsadhwani/yantra-research-lab";
const PAGES = [
  ["/", "Try it"],
  ["/research", "Research"],
  ["/scorecard", "Scorecard"],
  ["/track-record", "Track record"],
] as const;

export function Layout() {
  const health = useHealth();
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
      <Outlet />
    </AppShell>
  );
}
