import { Gauge, Lock, ShieldBan, UserCheck } from "lucide-react";
import { Kicker, Step } from "@agentic/console-kit/section";

const RULES = [
  [Gauge, "The more you try, the higher the bar", "Try enough ideas and one will look good by luck. So code counts every test on a market, and each doubling raises the bar."],
  [Lock, "The last two years stay locked", "They open once per market, for one strategy, ever. The database keeps the first opening and refuses every other one. When you have seen a market's answer, it is closed."],
  [ShieldBan, "Models never decide", "A model reads the idea, plans, proposes and doubts. Code runs each test, owns each number and gives the verdict."],
  [UserCheck, "Only a person approves", "In the full bench, a survivor waits for a name and a reason. Code refuses a decision without both. This public demo stops at the verdict."],
] as const;

export function HowItWorks() {
  return (
    <section id="how" className="border-t border-grid">
      <div className="mx-auto max-w-6xl px-6 py-12">
        <Kicker>How it stays honest</Kicker>
        <h2 className="text-3xl font-bold">Four rules, all in code</h2>
        <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {RULES.map(([Icon, title, text]) => (
            <li key={title} className="space-y-2 rounded-xl border bg-card p-4">
              <Step>
                <Icon className="size-5" />
              </Step>
              <h3 className="font-semibold">{title}</h3>
              <p className="text-sm text-ink2">{text}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
