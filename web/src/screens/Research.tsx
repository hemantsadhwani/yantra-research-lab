// "Research": saved work, marked as recordings. First the loop that picks its own next study, then
// six single studies. Every run that was recorded is here, good or bad.
import { useState } from "react";
import { ArrowRight, Check, UserCheck, X } from "lucide-react";
import { cn } from "@agentic/console-kit/cn";
import { StatusPill, type Tone } from "@agentic/console-kit/status-pill";
import { Tile } from "@agentic/console-kit/tile";
import { useSaved } from "@/api/client";
import type { SavedIdea, SavedProgramme, SavedProgrammes, SavedStudies } from "@/api/types";
import { Failed, Loading, PageHead } from "@/components/states";
import { StudyResult } from "@/components/StudyResult";
import { dayName } from "@/track/record";

const DECISION: Record<string, { word: string; tone: Tone }> = {
  survived: { word: "Survived", tone: "good" },
  rejected: { word: "Rejected", tone: "neutral" },
  stopped: { word: "Stopped early", tone: "warn" },
};
const choiceCls = (on: boolean) =>
  cn("min-h-11 rounded-lg border bg-card px-3 py-2 text-left text-sm hover:border-ring", on && "border-primary bg-wash-info font-medium");

function IdeaCard({ idea, waiting, run }: { idea: SavedIdea; waiting: boolean; run: number }) {
  return (
    <li id={`run-${run}-idea-${idea.number}`} className={cn("scroll-mt-24 rounded-xl border bg-card p-4", idea.survived && "border-good/50")}>
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="font-semibold">Idea {idea.number}</h4>
        {idea.because.length ? (
          <span className="inline-flex flex-wrap items-center gap-1 text-sm text-ink2">
            <ArrowRight aria-hidden className="size-3.5" />
            learned from
            {idea.because.map((number, i) => (
              <span key={number}>
                <a href={`#run-${run}-idea-${number}`} className="font-medium text-primary underline-offset-2 hover:underline">
                  idea {number}
                </a>
                {i < idea.because.length - 1 ? "," : ""}
              </span>
            ))}
          </span>
        ) : (
          <span className="text-sm text-muted-foreground">a first look</span>
        )}
        <StatusPill tone={idea.survived ? "good" : "neutral"} className="ml-auto">
          {idea.survived ? "Survived" : "Rejected"}
        </StatusPill>
      </div>
      <p className="mt-1">{idea.words}</p>
      <p className="mt-1 text-sm text-muted-foreground tabular-nums">
        {idea.chance === null || idea.chance === undefined ? "" : `Chance given before the test: ${Math.round(idea.chance * 100)}%. `}
        Score {idea.score}, bar {idea.bar}.
      </p>
      {idea.survived ? (
        <p className={cn("mt-2 flex items-start gap-2 text-sm", idea.planted ? "text-good" : "text-bad")}>
          {idea.planted ? <Check aria-hidden className="mt-0.5 size-4 shrink-0" /> : <X aria-hidden className="mt-0.5 size-4 shrink-0" />}
          {idea.planted ? "The true answer: this market holds a real pattern." : "The true answer: this market holds nothing. This one was luck."}
        </p>
      ) : null}
      {waiting ? (
        <p className="mt-2 flex items-start gap-2 text-sm text-ink2">
          <UserCheck aria-hidden className="mt-0.5 size-4 shrink-0" />
          Waits for a person to approve or reject it.
        </p>
      ) : null}
    </li>
  );
}

function Run({ run, number }: { run: SavedProgramme; number: number }) {
  return (
    <div className="space-y-4">
      <p className="text-sm text-ink2">
        <b className="text-foreground">Goal:</b> {run.goal} Limits: {run.max_studies} studies, {run.max_trials} settings. It used {run.ideas.length} studies and{" "}
        {run.trials} settings.
      </p>
      <ol className="grid gap-3 md:grid-cols-2">
        {run.ideas.map((idea) => (
          <IdeaCard key={idea.number} idea={idea} run={number} waiting={run.waiting.includes(idea.number)} />
        ))}
      </ol>
      <p className="rounded-xl border border-dashed px-4 py-3 text-sm">
        <b>It stopped itself:</b> {run.stopped}. It goes on only when a person signs for more.
      </p>
    </div>
  );
}

function Loop() {
  const saved = useSaved<SavedProgrammes>("programmes");
  const [picked, setPicked] = useState(0);
  if (saved.isPending) return <Loading what="the saved runs" />;
  if (saved.isError) return <Failed>{saved.error.message}</Failed>;
  const { runs, recorded, studies, real_survivors, lucky_survivors } = saved.data;
  return (
    <section aria-labelledby="loop" className="space-y-5">
      <div>
        <h2 id="loop" className="text-2xl font-bold">
          The agent picks its own next study
        </h2>
        <p className="mt-1 max-w-3xl text-ink2">
          Give it a goal with six hidden markets. A small decision model gives every idea a chance to survive and picks the best one. After each study it
          reads the lesson and picks again.
        </p>
        <p className="mt-1 text-sm text-muted-foreground">
          Five runs in a row, recorded on {dayName(recorded)}. All five are here. Rules did the work inside each study, so they cost nothing.
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Tile label="Studies in five runs" value={String(studies)} />
        <Tile label="Survivors on a real pattern" value={String(real_survivors)} />
        <Tile label="Survivors by luck" value={String(lucky_survivors)} />
      </div>
      <div role="group" aria-label="Pick a run" className="flex flex-wrap gap-2">
        {runs.map((run, i) => (
          <button key={i} type="button" aria-pressed={picked === i} className={choiceCls(picked === i)} onClick={() => setPicked(i)}>
            Run {i + 1} · {run.waiting.length} {run.waiting.length === 1 ? "survivor" : "survivors"}
          </button>
        ))}
      </div>
      <Run run={runs[picked]!} number={picked + 1} />
    </section>
  );
}

const judged = (right: boolean | null) => (right === null ? "no test ran" : right ? "verdict right" : "verdict wrong");

function Studies() {
  const saved = useSaved<SavedStudies>("studies");
  const [picked, setPicked] = useState(0);
  if (saved.isPending) return <Loading what="the saved studies" />;
  if (saved.isError) return <Failed>{saved.error.message}</Failed>;
  const { studies, recorded } = saved.data;
  return (
    <section aria-labelledby="studies" className="space-y-5">
      <div>
        <h2 id="studies" className="text-2xl font-bold">
          Six studies with real models
        </h2>
        <p className="mt-1 max-w-3xl text-ink2">
          The ideas and markets were written down first. Then each ran once, on {dayName(recorded)}. All six are here, with the one that got it wrong.
        </p>
      </div>
      <ul aria-label="Pick a study" className="grid gap-2 md:grid-cols-2">
        {studies.map(({ study, seconds }, i) => {
          const { word, tone } = DECISION[study.verdict!.decision]!;
          return (
            <li key={study.study}>
              <button type="button" aria-pressed={picked === i} className={cn(choiceCls(picked === i), "flex h-full w-full flex-wrap items-center gap-2")} onClick={() => setPicked(i)}>
                <span className="min-w-0 flex-1">
                  {study.idea}
                  <span className="block text-xs font-normal text-muted-foreground">
                    {seconds} s · {judged(study.truth!.right)}
                  </span>
                </span>
                <StatusPill tone={tone}>{word}</StatusPill>
              </button>
            </li>
          );
        })}
      </ul>
      <StudyResult key={picked} view={studies[picked]!.study} market={null} />
    </section>
  );
}

export function Research() {
  return (
    <>
      <PageHead note="Recordings, not live" title="What did it try," accent="and what did it learn?">
        Every idea names the lessons it came from. The markets are made up, so you can see which survivors were real and which were luck.
      </PageHead>
      <div className="mx-auto max-w-6xl space-y-14 px-6 pb-14">
        <Loop />
        <Studies />
      </div>
    </>
  );
}
