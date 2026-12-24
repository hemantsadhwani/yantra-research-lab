import { useCallback, useEffect, useEffectEvent, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import type { User } from "oidc-client-ts";
import { KEPT, useHealth } from "@/api/client";
import { finish, hasTrace, isReturning, leave, managerFor, nameOf, start } from "./oidc";
import { SessionContext, type Session } from "./session";
import { holdToken, isHeld, onRefused } from "./token";

type Known = Pick<Session, "status" | "name" | "note">;
const LOADING: Known = { status: "loading", name: "", note: "" };
const OFF: Known = { status: "off", name: "", note: "" };
const UNKNOWN: Known = { status: "unknown", name: "", note: "Your sign-in could not be checked. Load the page again in a moment." };
const UNFINISHED = "The sign-in did not finish. Try again.";
const ENDED = "Your sign-in has ended. Sign in again.";
const ELSEWHERE = "You signed out in another tab.";
const TABS = "yantra-sign-out"; // the open tabs tell each other here

/** Who is signed in, for the whole page. Where to sign in comes from the service. */
export function SessionProvider({ children }: { children: React.ReactNode }) {
  const health = useHealth();
  const place = health.data?.sign_in ?? null;
  const manager = useMemo(() => (place ? managerFor(place) : null), [place]);
  const [known, setKnown] = useState<Known>(LOADING);
  const navigate = useNavigate();
  const client = useQueryClient();

  const enter = useCallback((user: User) => {
    holdToken(user.access_token);
    setKnown({ status: "in", name: nameOf(user), note: "" });
  }, []);
  const forget = useCallback(
    (note: string) => {
      holdToken(null);
      client.removeQueries({ queryKey: [KEPT] }); // the next person at this screen must not see them
      setKnown({ status: "out", name: "", note });
    },
    [client],
  );
  // An event, not a dependency: `navigate` is new on every page, and this must run once.
  const goBackTo = useEffectEvent((path: string) => void navigate(path, { replace: true }));

  useEffect(() => {
    if (!manager) return;
    const out = (note: string) => (forget(note), void manager.removeUser());
    onRefused(out);
    const tabs = new BroadcastChannel(TABS);
    tabs.onmessage = () => isHeld() && out(ELSEWHERE);
    if (isReturning())
      finish(manager).then(
        ({ user, path }) => (enter(user), goBackTo(path)),
        () => out(UNFINISHED),
      );
    else void manager.getUser().then((user) => (user && !user.expired ? enter(user) : out(user ? ENDED : "")));
    return () => tabs.close();
  }, [manager, enter, forget]);

  const session = useMemo<Session>(() => {
    const now = place ? known : health.isPending ? LOADING : health.isError && hasTrace() ? UNKNOWN : OFF;
    return {
      ...now,
      signIn: () => void (manager && start(manager)),
      signOut: () => {
        if (!manager || !place) return;
        forget("");
        new BroadcastChannel(TABS).postMessage("out");
        void leave(manager, place);
      },
    };
  }, [health.isPending, health.isError, place, known, manager, forget]);
  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>;
}
