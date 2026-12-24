// "My studies": what the signed-in person's team kept. The service decides whose they are.
import { Link, useParams } from "react-router";
import { ArrowLeft } from "lucide-react";
import { Button } from "@agentic/console-kit/button";
import { useKeptStudies, useKeptStudy } from "@/api/client";
import type { StudyCard } from "@/api/types";
import { useSession } from "@/auth/session";
import { Failed, Loading, PageHead } from "@/components/states";
import { StudyResult } from "@/components/StudyResult";
import { DecisionPill } from "@/components/Verdict";

const LINK = "text-primary underline underline-offset-2";
const SHOWN = 50; // the service sends no more (LISTED in studies.py)
const when = (at: string) => new Date(at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });

function Card({ card }: { card: StudyCard }) {
  return (
    <li>
      <Link to={`/my-studies/${encodeURIComponent(card.id)}`} className="block rounded-xl border bg-card p-4 no-underline hover:bg-muted">
        <span className="flex flex-wrap items-center justify-between gap-2">
          <b className="text-foreground">{card.idea}</b>
          <DecisionPill decision={card.decision} />
        </span>
        <span className="mt-1 block text-sm text-muted-foreground">
          {card.market} · {card.by} · {when(card.at)}
        </span>
      </Link>
    </li>
  );
}

function List() {
  const kept = useKeptStudies();
  if (kept.isPending) return <Loading what="your studies" />;
  if (kept.isError) return <Failed>{kept.error.message}</Failed>;
  const { space, studies } = kept.data;
  return (
    <>
      <p className="mb-4 text-sm text-ink2">
        {space ? (
          <>
            Team <b>{space}</b>. Only people in this team can see these.
          </>
        ) : (
          "You are not in a team, so only you can see these."
        )}
      </p>
      {studies.length ? (
        <ul className="space-y-3">
          {studies.map((card) => (
            <Card key={card.id} card={card} />
          ))}
          {studies.length === SHOWN ? <li className="text-center text-sm text-muted-foreground">The latest {SHOWN} are shown.</li> : null}
        </ul>
      ) : (
        <p className="rounded-xl border bg-card p-6 text-center">
          Nothing kept yet. <Link to="/" className={LINK}>Run a study</Link>, and it appears here.
        </p>
      )}
    </>
  );
}

function One({ id }: { id: string }) {
  const kept = useKeptStudy(id);
  return (
    <>
      <Link to="/my-studies" className={`mb-4 inline-flex min-h-6 items-center gap-1 text-sm ${LINK}`}>
        <ArrowLeft aria-hidden className="size-4" />
        All studies
      </Link>
      {kept.isPending ? <Loading what="the study" /> : null}
      {kept.isError ? <Failed>{kept.error.message}</Failed> : null}
      {kept.data ? (
        <>
          <h2 className="text-2xl font-bold">{kept.data.study.idea}</h2>
          <p className="mt-1 mb-5 text-sm text-muted-foreground">
            {kept.data.study.market} · {kept.data.by} · {when(kept.data.at)}
          </p>
          <StudyResult view={kept.data.study} market={null} />
        </>
      ) : null}
    </>
  );
}

export function MyStudies() {
  const { id } = useParams();
  const session = useSession();
  return (
    <>
      <PageHead note="Private" title="The studies you ran," accent="kept for your team only.">
        Every study you run while signed in is kept here for a year, with its tests, its verdict and the true answer.
      </PageHead>
      <section aria-label="Kept studies" className="mx-auto max-w-4xl px-6 pb-14">
        {session.status === "loading" ? <Loading what="your sign-in" /> : null}
        {session.status === "off" ? <p className="text-center">Sign-in is not available here.</p> : null}
        {session.status === "out" ? (
          <p className="text-center">
            <Button type="button" onClick={session.signIn}>
              Sign in to see them
            </Button>
            <span className="mt-3 block text-sm text-muted-foreground">An admin gives out the accounts. Try it and the other pages need none.</span>
          </p>
        ) : null}
        {session.status === "in" ? id ? <One id={id} /> : <List /> : null}
      </section>
    </>
  );
}
