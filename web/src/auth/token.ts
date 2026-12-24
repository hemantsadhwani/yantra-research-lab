// The access token of the signed-in person, for every call to the service. It lives in memory; the
// sign-in library keeps its own copy for this tab only.
let current: string | null = null;
let whenRefused: (message: string) => void = () => {};

export const holdToken = (token: string | null) => void (current = token);
export const onRefused = (tell: (message: string) => void) => void (whenRefused = tell);

/** An ended token is sent too: the service then says so, and nobody turns into a visitor unseen. */
export const signedHeaders = (): Record<string, string> => (current ? { authorization: `Bearer ${current}` } : {});

export const isHeld = () => current !== null;

/** Call it for every refusal. A 401 to a signed-in person ends the session on the page. */
export function noteRefusal(status: number, message: string) {
  if (status === 401 && current) whenRefused(message);
}
