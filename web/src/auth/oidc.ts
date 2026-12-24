// Sign-in on Cognito's own page: authorization code with PKCE. The page never sees a password.
import { UserManager, WebStorageStateStore, type User } from "oidc-client-ts";
import type { Health } from "@/api/types";

export type Place = NonNullable<Health["sign_in"]>;
type Return = { path?: string };

const home = () => `${window.location.origin}/`;
const tabOnly = () => new WebStorageStateStore({ store: window.sessionStorage });

export function managerFor({ page, client }: Place): UserManager {
  return new UserManager({
    authority: page,
    // Given here, because Cognito's sign-in page does not publish its own addresses.
    metadata: { issuer: page, authorization_endpoint: `${page}/oauth2/authorize`, token_endpoint: `${page}/oauth2/token` },
    client_id: client,
    redirect_uri: home(),
    response_type: "code",
    scope: "openid",
    userStore: tabOnly(),
    stateStore: tabOnly(),
    automaticSilentRenew: false,
  });
}

/** True when Cognito just sent the person back, with a one-time code or with an error. */
export function isReturning(search = window.location.search): boolean {
  const query = new URLSearchParams(search);
  return query.has("state") && (query.has("code") || query.has("error"));
}

/** Change the one-time code into a token, and say which page the person came from. */
export async function finish(manager: UserManager): Promise<{ user: User; path: string }> {
  const address = window.location.href;
  window.history.replaceState(null, "", "/"); // the code leaves the address bar before anything else runs
  const user = await manager.signinRedirectCallback(address);
  user.refresh_token = undefined; // not kept: after an hour the person signs in again
  await manager.storeUser(user);
  return { user, path: safePath((user.state as Return | undefined)?.path) };
}

/** Only a path on this site. "//other.site" would lead away from it. */
export const safePath = (path: unknown): string => (typeof path === "string" && /^\/(?![/\\])/.test(path) ? path : "/");

export const start = (manager: UserManager) => manager.signinRedirect({ state: { path: window.location.pathname } satisfies Return });

/** This tab holds a sign-in, or is just coming back with one. Known without asking the service. */
export const hasTrace = () => isReturning() || Object.keys(window.sessionStorage).some((key) => key.startsWith("oidc.user:"));

/** Forget the token here, then end the session at Cognito too. */
export async function leave(manager: UserManager, { page, client }: Place) {
  await manager.removeUser();
  // The Back button can bring this page back as it was, private studies and all. Then it starts afresh.
  window.addEventListener("pageshow", (event) => event.persisted && window.location.reload());
  window.location.assign(`${page}/logout?${new URLSearchParams({ client_id: client, logout_uri: home() })}`);
}

export const nameOf = (user: User): string => String(user.profile["cognito:username"] ?? "you");
