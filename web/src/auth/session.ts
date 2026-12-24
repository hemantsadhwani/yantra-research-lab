import { createContext, useContext } from "react";

export type Session = {
  /** "off": this console has no sign-in. "unknown": there is a sign-in here, but the service could not be asked */
  status: "loading" | "unknown" | "off" | "out" | "in";
  name: string;
  /** why the person is signed out, when it was not their choice */
  note: string;
  signIn: () => void;
  signOut: () => void;
};

export const NO_SESSION: Session = { status: "off", name: "", note: "", signIn: () => {}, signOut: () => {} };
export const SessionContext = createContext<Session>(NO_SESSION);
/** Not settled yet who this is: a study started now would run as a visitor's, and not be kept. */
export const isUnsettled = ({ status }: Session) => status === "loading" || status === "unknown";
export const useSession = () => useContext(SessionContext);
