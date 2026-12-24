import { afterEach, describe, expect, it, vi } from "vitest";
import { fold, IDLE } from "@/study/run";
import { isReturning, managerFor, safePath } from "./oidc";
import { holdToken, noteRefusal, onRefused, signedHeaders } from "./token";

afterEach(() => holdToken(null));

describe("sign-in", () => {
  it("goes back only to a page of this site", () => {
    expect(["/my-studies", "//evil.site", "/\\evil.site", "https://evil.site", undefined].map(safePath)).toEqual(["/my-studies", "/", "/", "/", "/"]);
  });

  it("knows Cognito's answer from an ordinary visit", () => {
    expect(["?code=a&state=b", "?error=x&state=b", "?code=a", ""].map(isReturning)).toEqual([true, true, false, false]);
  });

  it("asks with PKCE, so a stolen code alone is worth nothing", () => {
    const request = managerFor({ page: "https://sign-in.example", client: "app" }).settings;
    expect([request.response_type, request.disablePKCE, request.client_secret]).toEqual(["code", false, undefined]);
  });
});

describe("the token", () => {
  it("goes with a call only while someone is signed in", () => {
    expect(signedHeaders()).toEqual({});
    holdToken("t");
    expect(signedHeaders()).toEqual({ authorization: "Bearer t" });
  });

  it("ends the session on a 401, and only then", () => {
    const told = vi.fn();
    onRefused(told);
    noteRefusal(401, "for a visitor");
    holdToken("t");
    noteRefusal(429, "a limit");
    noteRefusal(401, "Your sign-in has ended.");
    expect(told.mock.calls).toEqual([["Your sign-in has ended."]]);
  });
});

it("a finished study says where it is kept", () => {
  const kept = fold(IDLE, { type: "CUSTOM", name: "kept", value: { id: "42" } });
  expect([IDLE.kept, kept.kept]).toEqual([undefined, "42"]);
});
